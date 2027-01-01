import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from elf_audit import audit, inspect
from build_modules import package

BASH = shutil.which('bash') if sys.platform != 'win32' else r'C:\Program Files\Git\bin\bash.exe'

class AbiTests(unittest.TestCase):
    def setUp(self):
        self.native = {'libbridge.so': {'soname': 'libbridge.so', 'exports': {'JNI_OnLoad': {'versions': [], 'unversioned': True}},
                                      'imports': [{'name': 'private_api', 'version': 'OEM_16', 'weak': False}],
                                      'needed': ['libhwui.so']}}
        self.baseline = {'libraries': {'libhwui.so': {'exports': {'private_api': {'versions': ['OEM_16'], 'unversioned': True}}}}}

    def test_exact_version_resolves(self):
        self.assertTrue(audit(self.native, self.baseline)['passed'])

    def test_same_name_wrong_private_version_is_rejected(self):
        self.baseline['libraries']['libhwui.so']['exports']['private_api']['versions'] = ['OEM_15']
        self.assertFalse(audit(self.native, self.baseline)['passed'])

    def test_missing_needed_library_is_rejected(self):
        self.baseline['libraries'].clear()
        result = audit(self.native, self.baseline)
        self.assertFalse(result['passed'])
        self.assertIn('dependency absent', result['errors'][0])

    def test_unresolved_weak_symbol_is_reported(self):
        self.native['libbridge.so']['imports'][0].update(name='optional', weak=True)
        result = audit(self.native, self.baseline)
        self.assertTrue(result['passed'])
        self.assertEqual(len(result['unresolved_weak_imports']), 1)

    def test_renamed_soname_and_missing_jni_are_rejected(self):
        self.native['libbridge.so']['soname'] = 'wrong.so'
        self.native['libbridge.so']['exports'].clear()
        self.assertEqual(len(audit(self.native, self.baseline)['errors']), 2)

    def test_elf64_is_rejected_before_tool_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'bad.so'
            path.write_bytes(b'\x7fELF\x02\x01' + bytes(40))
            with self.assertRaisesRegex(ValueError, 'ARM ELF32'):
                inspect(path, readelf='must-not-run')

class PackagingTests(unittest.TestCase):
    def test_package_root_permissions_and_line_endings(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            source = path / 'module'
            source.mkdir()
            (source / 'module.prop').write_bytes(b'id=fixture\r\n')
            target = path / 'fixture.zip'
            package(source, target, {'verify.sh': b'#!/system/bin/sh\r\n'})
            with zipfile.ZipFile(target) as archive:
                self.assertEqual(archive.read('module.prop'), b'id=fixture\n')
                self.assertEqual(archive.getinfo('verify.sh').external_attr >> 16 & 0o777, 0o755)
                self.assertEqual(archive.getinfo('module.prop').external_attr >> 16 & 0o777, 0o644)

    def test_staged_sample_cannot_accidentally_mount(self):
        self.assertTrue((ROOT / 'module' / 'skip_mount').is_file())
        self.assertRegex((ROOT / 'module' / 'customize.sh').read_text(encoding='utf-8'), r'touch "\$MODPATH/skip_mount"')

class InstallerTests(unittest.TestCase):
    @unittest.skipUnless(Path(BASH or '').exists() or shutil.which(BASH or ''), 'bash unavailable')
    def test_public_library_merge_preserves_oem_entries_and_deduplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, target = Path(tmp) / 'original.txt', Path(tmp) / 'merged.txt'
            source.write_text('# OEM list\nlibc.so\nlibvendor_oem.so nopreload\nlibwebviewchromium_plat_support.so\nlibwebviewchromium_plat_support.so 32\n', encoding='utf-8')
            result = subprocess.run([BASH, str(ROOT / 'release' / 'merge-public-libraries.sh'), str(source), str(target)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            text = target.read_text(encoding='utf-8')
            self.assertIn('# OEM list\nlibc.so\nlibvendor_oem.so nopreload\n', text)
            self.assertEqual(text.count('libwebviewchromium_plat_support.so'), 1)
            self.assertIn('libwebviewchromium_plat_support.so nopreload\n', text)

    @unittest.skipUnless(Path(BASH or '').exists() or shutil.which(BASH or ''), 'bash unavailable')
    def test_public_library_merge_adds_missing_bridge(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, target = Path(tmp) / 'original.txt', Path(tmp) / 'merged.txt'
            source.write_text('libc.so\n', encoding='utf-8')
            result = subprocess.run([BASH, str(ROOT / 'release' / 'merge-public-libraries.sh'), str(source), str(target)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(target.read_text(encoding='utf-8'), 'libc.so\nlibwebviewchromium_plat_support.so nopreload\n')

    @unittest.skipUnless(Path(BASH or '').exists() or shutil.which(BASH or ''), 'bash unavailable')
    def test_rejects_non_ksu_before_touching_payload(self):
        script = 'abort(){ echo "$1"; exit 43; }; KSU=false; source "$1"'
        result = subprocess.run([BASH, '-c', script, 'harness', str(ROOT / 'release' / 'customize.sh')], capture_output=True, text=True)
        self.assertEqual(result.returncode, 43)
        self.assertIn('KernelSU', result.stdout)

    def check_installer_sdk(self, sdk):
        # Stop at the zygote check so no payload or Android tools are needed.
        script = '''
            abort(){ echo "$1"; exit 43; }
            getprop(){
                case "$1" in
                    ro.build.version.sdk) echo "$mock_sdk" ;;
                    ro.zygote) echo unsupported ;;
                esac
            }
            mock_sdk=$2
            MODPATH=/test/wearos_webview
            KSU=true
            BOOTMODE=true
            source "$1"
        '''
        result = subprocess.run([BASH, '-c', script, 'harness', str(ROOT / 'release' / 'customize.sh'), sdk],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 43, result.stderr)
        return result.stdout

    @unittest.skipUnless(Path(BASH or '').exists() or shutil.which(BASH or ''), 'bash unavailable')
    def test_android_16_and_17_continue_to_architecture_check(self):
        for sdk in ['36', '37']:
            with self.subTest(sdk=sdk):
                self.assertIn('Unsupported zygote', self.check_installer_sdk(sdk))

    @unittest.skipUnless(Path(BASH or '').exists() or shutil.which(BASH or ''), 'bash unavailable')
    def test_rejects_wrong_sdk_before_payload_access(self):
        for sdk in ['35', '38', '', '37beta']:
            with self.subTest(sdk=sdk):
                self.assertIn('SDK 36 or 37', self.check_installer_sdk(sdk))

    @unittest.skipUnless(Path(BASH or '').exists() or shutil.which(BASH or ''), 'bash unavailable')
    def test_shell_syntax(self):
        for script in ROOT.rglob('*.sh'):
            if any(x in script.parts for x in ['research', 'native-out', 'dist', '.tmp-minimal-src']):
                continue
            result = subprocess.run([BASH, '-n', str(script)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, f'{script}: {result.stderr}')

class SourceLockTests(unittest.TestCase):
    def test_snapshot_is_same_firmware_and_arm32(self):
        snapshot = json.loads((ROOT / 'config' / 'device-abi.json').read_text(encoding='utf-8'))
        self.assertEqual(snapshot['firmware']['sdk'], 36)
        self.assertEqual(snapshot['firmware']['abi'], 'armeabi-v7a')
        self.assertTrue(all(x['elf_class'] == 32 and x['machine'] == 'ARM' for x in snapshot['libraries'].values()))
        self.assertIn('libhwui.so', snapshot['libraries'])
        self.assertIn('libnativeloader.so', snapshot['libraries'])

if __name__ == '__main__':
    unittest.main()

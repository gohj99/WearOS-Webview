"""Package only source-built libraries whose audit and provenance match exactly."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
from build_modules import package

ROOT = Path(__file__).resolve().parents[1]

def release_entries(native):
    lock = json.loads((ROOT / 'config' / 'build-lock.json').read_text(encoding='utf-8'))
    baseline = json.loads((ROOT / 'config' / 'device-abi.json').read_text(encoding='utf-8'))
    audit = json.loads((native / 'elf-audit.json').read_text(encoding='utf-8'))
    provenance = json.loads((native / 'provenance.json').read_text(encoding='utf-8'))
    if not audit['passed'] or audit['errors']:
        raise ValueError('Native ABI audit did not pass')
    if audit['firmware'] != baseline['firmware'] or provenance['build_lock'] != lock:
        raise ValueError('Audit/provenance belongs to another firmware or source configuration')
    required_files = {'libwebviewchromium_loader.so', 'libwebviewchromium_plat_support.so', 'minimal-source-manifest.json', 'elf-audit.json'}
    if set(provenance['files']) != required_files:
        raise ValueError('Provenance is incomplete')
    for name, expected in provenance['files'].items():
        if Path(name).name != name:
            raise ValueError('Unsafe provenance filename: ' + name)
        source = native / name
        if not source.is_file() or hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError('Provenance checksum mismatch: ' + name)
    entries = {}
    for name in ['libwebviewchromium_loader.so', 'libwebviewchromium_plat_support.so']:
        raw = (native / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != audit['built'][name]['sha256']:
            raise ValueError('Library changed after the ABI audit: ' + name)
        if raw[:6] != b'\x7fELF\x01\x01' or int.from_bytes(raw[18:20], 'little') != 40:
            raise ValueError('Expected ARM ELF32: ' + name)
        entries['system/lib/' + name] = raw
    apk = ROOT / 'downloads' / ('aosp-webview-' + lock['apk_version'] + '-arm-TEST-ONLY.apk')
    raw = apk.read_bytes()
    if hashlib.sha256(raw).hexdigest() != lock['apk_sha256']:
        raise ValueError('APK checksum mismatch')
    entries['system/app/GW7WebView/GW7WebView.apk'] = raw
    entries['customize.sh'] = (ROOT / 'release' / 'customize.sh').read_bytes()
    entries['merge-public-libraries.sh'] = (ROOT / 'release' / 'merge-public-libraries.sh').read_bytes()
    entries['verify.sh'] = (ROOT / 'scripts' / 'verify-after-boot.sh').read_bytes()
    entries['system/etc/permissions/android.software.webview.xml'] = (ROOT / 'module' / 'system' / 'etc' / 'permissions' / 'android.software.webview.xml').read_bytes()
    entries['firmware-fingerprint.txt'] = (baseline['firmware']['fingerprint'] + '\n').encode()
    checks = [f'{x["sha256"]}  {x["device_path"]}' for x in baseline['libraries'].values()]
    checks.extend([
        baseline['firmware']['services_sha256'] + '  /system/framework/services.jar',
        baseline['firmware']['framework_sha256'] + '  /system/framework/framework.jar'])
    entries['device-dependencies.sha256'] = ('\n'.join(checks) + '\n').encode()
    entries['module.prop'] = (f'id=gw7_webview_restore\nname=WearOS WebView (SM-L315F experimental)\n'
        f'version={lock["module_version"]}\nversionCode={lock["module_version_code"]}\n'
        'author=gohj99\ndescription=ARM32 AOSP16 source-built platform bridges and WebView134 TEST prebuilt. Requires the exact audited Samsung firmware and Magic Mount-rs.\n').encode()
    for name in ['provenance.json', 'elf-audit.json']:
        entries[name] = (native / name).read_bytes()
    for item in (native / 'licenses').glob('*'):
        if item.is_file():
            entries['licenses/' + item.name] = item.read_bytes()
    if len([x for x in entries if x.startswith('licenses/')]) < 2:
        raise ValueError('Required AOSP notices are missing')
    entries['licenses/project-LICENSE'] = (ROOT / 'LICENSE').read_bytes()
    entries['RELEASE_NOTES.md'] = (ROOT / 'docs' / 'RELEASE_NOTES.md').read_bytes()
    # Hash exact LF-normalized bytes as packaged by build_modules.package().
    for name in list(entries):
        if name.endswith(('.sh', '.prop', '.xml', '.txt')):
            entries[name] = entries[name].replace(b'\r\n', b'\n')
    checksum_names = [x for x in entries if x.startswith('system/')]
    entries['payload.sha256'] = (''.join(hashlib.sha256(entries[x]).hexdigest() + '  ' + x + '\n' for x in sorted(checksum_names))).encode()
    return lock, entries

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--native-dir', type=Path, required=True)
    args = parser.parse_args()
    lock, entries = release_entries(args.native_dir)
    out = ROOT / 'dist' / 'release'
    out.mkdir(parents=True, exist_ok=True)
    # A fresh output directory prevents old artifacts from entering a new release.
    if any(out.iterdir()):
        raise SystemExit('dist/release must be empty; archive the previous result first')
    target = out / ('WearOS-Webview-' + lock['module_version'] + '-arm32.zip')
    # Supply an empty source directory; the staged module is deliberately excluded.
    empty = ROOT / 'native-out' / 'package-empty'
    empty.mkdir(parents=True, exist_ok=True)
    if any(empty.iterdir()):
        raise SystemExit('Expected an empty packaging source')
    package(empty, target, entries)
    with zipfile.ZipFile(target) as archive:
        assert 'skip_mount' not in archive.namelist()
        assert 'sepolicy.rule' not in archive.namelist()
        assert 'post-fs-data.sh' not in archive.namelist()
    for name in ['provenance.json', 'elf-audit.json']:
        shutil.copy2(args.native_dir / name, out / name)
    source_manifest = args.native_dir / 'minimal-source-manifest.json'
    if source_manifest.is_file():
        shutil.copy2(source_manifest, out / source_manifest.name)
    hashes = ''.join(hashlib.sha256(item.read_bytes()).hexdigest() + '  ' + item.name + '\n'
                     for item in sorted(out.iterdir()) if item.is_file())
    (out / 'SHA256SUMS').write_text(hashes, encoding='utf-8')

"""Prepare a staged installation before its first boot, without Android/root."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_safety import BASH, ROOT


@unittest.skipUnless(Path(BASH or '').exists() or shutil.which(BASH or ''), 'bash unavailable')
class EnhancedModeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.module = Path(self.tmp.name)/'wearos_webview'
        (self.module/'system/etc').mkdir(parents=True)
        for name in ['control.sh', 'merge-public-libraries.sh']:
            shutil.copyfile(ROOT/'release'/name, self.module/name)
        (self.module/'public.libraries.base.txt').write_text(
            '# OEM\nlibc.so\nliboem.so nopreload\nlibwebviewchromium_plat_support.so nopreload\n')

    def tearDown(self):
        self.tmp.cleanup()

    def control(self, mode):
        return subprocess.run([BASH, (self.module/'control.sh').as_posix(), mode],
                              capture_output=True, text=True, timeout=10)

    def test_gwh_can_prepare_enhanced_mode_in_staged_directory_before_reboot(self):
        result = self.control('enhanced')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.module/'mode').read_text(), 'enhanced\n')
        libraries = (self.module/'system/etc/public.libraries.txt').read_text()
        self.assertIn('liboem.so nopreload\n', libraries)
        self.assertIn('libwebviewchromium_plat_support.so\n', libraries)
        self.assertNotIn('libwebviewchromium_plat_support.so nopreload', libraries)
        self.assertIn('REBOOT_REQUIRED=1', result.stdout)
        self.assertIn('BOOT_MODE=pending', self.control('status').stdout)

    def test_basic_mode_restores_demand_loading_and_boot_prepare_is_idempotent(self):
        self.assertEqual(self.control('enhanced').returncode, 0)
        self.assertEqual(self.control('prepare').returncode, 0)
        self.assertEqual(self.control('basic').returncode, 0)
        self.assertEqual(self.control('prepare').returncode, 0)
        libraries = (self.module/'system/etc/public.libraries.txt').read_text()
        self.assertEqual(libraries.count('libwebviewchromium_plat_support.so'), 1)
        self.assertIn('libwebviewchromium_plat_support.so nopreload\n', libraries)

    def test_failed_prepare_does_not_report_new_mode_saved(self):
        self.assertEqual(self.control('basic').returncode, 0)
        (self.module/'public.libraries.base.txt').unlink()
        result = self.control('enhanced')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((self.module/'mode').read_text(), 'basic\n')

    def test_unknown_mode_cannot_change_configuration(self):
        self.assertNotEqual(self.control('enhanced;reboot').returncode, 0)
        self.assertFalse((self.module/'mode').exists())


if __name__ == '__main__':
    unittest.main()

"""Exercise provider selection without a Binder ShellCommand or Android device."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_device_preflight import JAVA, JAVAC, ROOT

STUBS = {
    'android/os/BaseBundle.java': '''package android.os;
public class BaseBundle {
    public String value="libwebviewchromium.so";
    public String getString(String key) { return value; }
}''',
    'android/os/Looper.java': '''package android.os;
public class Looper {
    public static Looper main, current;
    public static int prepares;
    public static Looper getMainLooper() { return main; }
    public static Looper myLooper() { return current; }
    public static void prepareMainLooper() { prepares++; main=current=new Looper(); }
}''',
    'android/content/pm/ApplicationInfo.java': '''package android.content.pm;
public class ApplicationInfo {
    public int flags=1;
    public android.os.BaseBundle metaData=new android.os.BaseBundle();
}''',
    'android/content/pm/PackageManager.java': '''package android.content.pm;
public class PackageManager {
    public static class NameNotFoundException extends Exception {}
    public String mode;
    public PackageManager(String mode) { this.mode=mode; }
    public ApplicationInfo getApplicationInfo(String name,int flags) throws NameNotFoundException {
        if(!"com.android.webview".equals(name)||flags!=128) throw new AssertionError("query contract");
        if("absent".equals(mode)) throw new NameNotFoundException();
        if("binder".equals(mode)) throw new IllegalStateException("Failed transaction (2147483646)");
        if("denied".equals(mode)) throw new SecurityException("Binder access denied");
        if("null".equals(mode)) return null;
        ApplicationInfo info=new ApplicationInfo();
        if("data".equals(mode)) info.flags=0;
        if("metadata".equals(mode)) info.metaData=null;
        if("library".equals(mode)) info.metaData.value="libother.so";
        return info;
    }
}''',
    'org/wearos/webview/QueryHarness.java': '''package org.wearos.webview;
import java.lang.reflect.InvocationTargetException;
import java.nio.file.*;
public class QueryHarness {
    public static void main(String[] args) throws Exception {
        if(args[0].equals("looper")) {
            WearPreflight.prepareLooper(); WearPreflight.prepareLooper();
            if(android.os.Looper.prepares!=1) throw new AssertionError("Looper preparation repeated");
            System.out.println("LOOPER_READY"); return;
        }
        if(args[0].equals("bad-looper")) {
            android.os.Looper.current=new android.os.Looper();
            WearPreflight.prepareLooper(); return;
        }
        String result=WearPreflight.provider(new android.content.pm.PackageManager(args[0]),Boolean.parseBoolean(args[1]));
        WearPreflight.writeProviderState(args[2],result);
        System.out.println("RESULT "+new String(Files.readAllBytes(Paths.get(args[2])),"US-ASCII").trim());
    }
}''',
}


@unittest.skipUnless(JAVA and JAVAC, 'JDK unavailable')
class ProviderQueryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        sources = []
        for name, text in STUBS.items():
            path = cls.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')
            sources.append(str(path))
        subprocess.run([JAVAC, '--release', '8', '-d', str(cls.root),
                        str(ROOT / 'preflight/WearPreflight.java'), *sources],
                       check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def query(self, mode, force=False):
        result_file = self.root / 'provider-state.txt'
        if result_file.exists():
            result_file.unlink()
        result = subprocess.run([JAVA, '-cp', str(self.root), 'org.wearos.webview.QueryHarness',
                                 mode, str(force).lower(), str(result_file)],
                                capture_output=True, text=True, timeout=10)
        return result, result_file

    def test_confirmed_absence_selects_supply(self):
        result, path = self.query('absent')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(path.read_text(), 'supply\n')

    def test_existing_system_provider_is_retained(self):
        result, path = self.query('system')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(path.read_text(), 'reuse\n')

    def test_previous_module_provider_is_restaged(self):
        result, path = self.query('system', force=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(path.read_text(), 'supply\n')

    def test_transaction_and_permission_failures_never_mean_absent(self):
        for mode in ['binder', 'denied', 'null']:
            with self.subTest(mode=mode):
                result, path = self.query(mode)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(path.exists(), result.stdout)
        result, _ = self.query('binder')
        self.assertIn('2147483646', result.stderr)

    def test_existing_invalid_provider_is_not_overwritten(self):
        for mode in ['data', 'metadata', 'library']:
            with self.subTest(mode=mode):
                result, path = self.query(mode)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(path.exists(), result.stdout)

    def test_looper_is_prepared_once(self):
        result, _ = self.query('looper')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('LOOPER_READY', result.stdout)

    def test_unexpected_looper_state_is_reported(self):
        result, _ = self.query('bad-looper')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Unexpected existing Looper', result.stderr)


if __name__ == '__main__':
    unittest.main()

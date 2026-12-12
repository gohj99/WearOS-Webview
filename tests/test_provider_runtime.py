"""Execute the data-update decision with PackageManager fixtures, including failure cases."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_device_preflight import JAVA, JAVAC, ROOT
from test_provider_query import STUBS


@unittest.skipUnless(JAVA and JAVAC, 'JDK unavailable')
class ProviderRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        sources = dict(STUBS)
        sources.pop('org/wearos/webview/QueryHarness.java')
        sources.update({
            'android/content/Context.java': '''package android.content;
public class Context {
  public android.content.pm.PackageManager getPackageManager() { return new android.content.pm.PackageManager(); }
}''',
            'android/app/ActivityThread.java': '''package android.app;
public class ActivityThread {
  public static ActivityThread systemMain() { return new ActivityThread(); }
  public android.content.Context getSystemContext() { return new android.content.Context(); }
}''',
            'android/content/pm/ApplicationInfo.java': '''package android.content.pm;
public class ApplicationInfo {
  public int flags=1;
  public String sourceDir="/system/app/WearOSWebview/WearOSWebview.apk";
  public String[] splitSourceDirs;
  public android.os.BaseBundle metaData=new android.os.BaseBundle();
}''',
            'android/content/pm/Signature.java': '''package android.content.pm;
public class Signature {
  public byte[] data=new byte[]{1,2,3};
  public byte[] toByteArray() { return data; }
}''',
            'android/content/pm/PackageInfo.java': '''package android.content.pm;
public class PackageInfo {
  public String packageName="com.android.webview";
  public ApplicationInfo applicationInfo=new ApplicationInfo();
  public Signature[] signatures=new Signature[]{new Signature()};
  public long version=100;
  public long getLongVersionCode() { return version; }
}''',
            'android/content/pm/PackageManager.java': '''package android.content.pm;
public class PackageManager {
  public static class NameNotFoundException extends Exception {}
  public PackageInfo getPackageInfo(String pkg, int flags) {
    if(!pkg.equals("com.android.webview") || flags!=192) throw new AssertionError("query");
    String mode=System.getProperty("fixture");
    if(mode.equals("binder")) throw new IllegalStateException("Binder failed");
    PackageInfo info=new PackageInfo();
    if(mode.equals("data") || mode.equals("newer") || mode.equals("data-only")) {
      info.applicationInfo.sourceDir="/data/app/provider/base.apk";
      info.applicationInfo.flags=129;
    }
    if(mode.equals("newer")) info.version=200;
    if(mode.equals("old")) info.version=99;
    if(mode.equals("data-only")) info.applicationInfo.flags=0;
    if(mode.equals("signer")) info.signatures[0].data=new byte[]{9};
    if(mode.equals("metadata")) info.applicationInfo.metaData=null;
    if(mode.equals("split")) info.applicationInfo.splitSourceDirs=new String[]{"/system/app/provider/split.apk"};
    return info;
  }
  public PackageInfo getPackageArchiveInfo(String path, int flags) { return new PackageInfo(); }
}''',
        })
        files = []
        for name, text in sources.items():
            path = cls.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')
            files.append(str(path))
        subprocess.run([JAVAC, '--release', '8', '-d', str(cls.root),
                        str(ROOT/'preflight/WearPreflight.java'), str(ROOT/'preflight/ProviderRuntime.java'),
                        *files], check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_fixture(self, fixture, operation='plan'):
        return subprocess.run([JAVA, '-Dfixture='+fixture, '-cp', str(self.root),
                               'org.wearos.webview.ProviderRuntime', operation, '/candidate.apk'],
                              capture_output=True, text=True, timeout=10)

    def test_system_base_requests_same_version_update(self):
        result = self.run_fixture('system')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('ACTION=install', result.stdout)

    def test_same_or_newer_data_update_is_retained(self):
        for fixture in ['data', 'newer']:
            result = self.run_fixture(fixture)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('ACTION=ready', result.stdout)
            self.assertIn('PROVIDER_SYSTEM=1', result.stdout)

    def test_only_real_data_update_verifies(self):
        self.assertEqual(self.run_fixture('data', 'verify').returncode, 0)
        self.assertNotEqual(self.run_fixture('system', 'verify').returncode, 0)

    def test_bad_package_states_cannot_trigger_installation(self):
        for fixture in ['old', 'data-only', 'signer', 'metadata', 'binder', 'split']:
            with self.subTest(fixture=fixture):
                result = self.run_fixture(fixture)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn('ACTION=', result.stdout)


if __name__ == '__main__':
    unittest.main()

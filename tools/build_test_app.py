"""Build the Java-only on-watch test app using the already installed Android SDK."""
from pathlib import Path
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'test-app' / 'build'
SDK = Path(r'D:\Android\Sdk')
TOOLS = SDK / 'build-tools' / '36.0.0'
ANDROID = SDK / 'platforms' / 'android-36' / 'android.jar'
JDK = Path(r'C:\Program Files\Java\jdk-17')

def run(args):
    result = subprocess.run([str(x) for x in args], capture_output=True)
    with (BUILD / 'build.log').open('ab') as log:
        log.write(result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError(result.stdout.decode(errors='replace') + result.stderr.decode(errors='replace'))

if __name__ == '__main__':
    BUILD.mkdir(parents=True, exist_ok=True)
    (BUILD / 'build.log').write_bytes(b'')
    classes = BUILD / 'classes'
    dex = BUILD / 'dex'
    classes.mkdir(exist_ok=True)
    dex.mkdir(exist_ok=True)
    run([JDK / 'bin' / 'javac.exe', '-encoding', 'UTF-8', '-source', '8', '-target', '8',
         '-bootclasspath', ANDROID, '-d', classes,
         ROOT / 'test-app' / 'src' / 'local' / 'gw7' / 'webviewtest' / 'MainActivity.java'])
    run([TOOLS / 'd8.bat', '--min-api', '26', '--lib', ANDROID, '--output', dex,
         *sorted(classes.rglob('*.class'))])
    unsigned = BUILD / 'unsigned.apk'
    run([TOOLS / 'aapt2.exe', 'link', '-I', ANDROID, '--manifest',
         ROOT / 'test-app' / 'AndroidManifest.xml', '-o', unsigned])
    with zipfile.ZipFile(unsigned, 'a', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(dex / 'classes.dex', 'classes.dex')
    aligned = BUILD / 'aligned.apk'
    run([TOOLS / 'zipalign.exe', '-f', '4', unsigned, aligned])
    key = BUILD / 'local-test-key.p12'
    if not key.exists():
        run([JDK / 'bin' / 'keytool.exe', '-genkeypair', '-keystore', key, '-storetype', 'PKCS12',
             '-storepass', 'localtest', '-alias', 'gw7-test', '-keyalg', 'RSA', '-keysize', '2048',
             '-validity', '3650', '-dname', 'CN=GW7 Local Test Only'])
    out = ROOT / 'dist' / 'gw7-webview-test-0.1.apk'
    out.parent.mkdir(exist_ok=True)
    run([TOOLS / 'apksigner.bat', 'sign', '--ks', key, '--ks-pass', 'pass:localtest',
         '--ks-key-alias', 'gw7-test', '--out', out, aligned])
    run([TOOLS / 'apksigner.bat', 'verify', '--verbose', out])
    print(out)

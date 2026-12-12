"""Build a dex JAR for app_process; this never installs an APK."""
import os
from pathlib import Path
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]

if __name__ == '__main__':
    sdk = Path(os.environ.get('ANDROID_SDK_ROOT',os.environ.get('ANDROID_HOME','D:/Android/Sdk')))
    java_home = os.environ.get('JAVA_HOME')
    javac = str(Path(java_home)/'bin'/('javac.exe' if os.name=='nt' else 'javac')) if java_home else shutil.which('javac')
    d8 = sdk / 'build-tools/36.0.0' / ('d8.bat' if os.name=='nt' else 'd8')
    out = ROOT / 'native-out/preflight-build'
    classes = out / 'classes'
    dex = out / 'dex'
    classes.mkdir(parents=True,exist_ok=True)
    dex.mkdir(exist_ok=True)
    subprocess.run([javac,'--release','8','-encoding','UTF-8','-d',str(classes),
                    *[str(p) for p in (ROOT/'preflight').glob('*.java')]],check=True)
    subprocess.run([str(d8),'--min-api','26','--lib',str(sdk/'platforms/android-36/android.jar'),
                    '--output',str(dex),*[str(p) for p in classes.rglob('*.class')]],check=True)
    with zipfile.ZipFile(ROOT/'native-out/preflight.jar','w',zipfile.ZIP_DEFLATED) as z:
        z.write(dex/'classes.dex','classes.dex')

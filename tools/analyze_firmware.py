"""Read DEX class definitions (not string hits) and decompile selected classes."""
from pathlib import Path
import hashlib
import json
import struct
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
INPUT = Path(r'F:\gw7\root\vpn\live-20261127\jars\system\framework')
OUT = ROOT / 'research' / 'samsung'
JADX = Path(r'F:\gw7\root\research-tools\jadx-1.5.6\bin\jadx.bat')

def class_defs(data):
    def u32(offset):
        return struct.unpack_from('<I', data, offset)[0]
    def string(idx):
        pos = u32(u32(60) + idx * 4)
        while data[pos] & 128:
            pos += 1
        pos += 1
        return data[pos:data.index(b'\0', pos)].decode('utf-8', errors='replace')
    types = [string(u32(u32(68) + idx * 4)) for idx in range(u32(64))]
    return [types[u32(u32(100) + idx * 32)] for idx in range(u32(96))]

if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    inventory = []
    targets = {
        'services.jar': ['com.android.server.SystemServer',
                         'com.android.server.webkit.WebViewUpdateService',
                         'com.android.server.webkit.WebViewUpdateServiceImpl',
                         'com.android.server.webkit.WebViewUpdateServiceImpl2',
                         'com.android.server.webkit.SystemImpl'],
        'framework.jar': ['android.webkit.WebViewFactory',
                          'android.webkit.WebViewFactoryProvider',
                          'android.webkit.WebViewLibraryLoader'],
    }
    for name, classes in targets.items():
        jar = INPUT / name
        defined = []
        with zipfile.ZipFile(jar) as archive:
            for member in archive.namelist():
                if member.endswith('.dex'):
                    defined.extend(class_defs(archive.read(member)))
        selected = [x for x in defined if 'webkit' in x.lower() or x == 'Lcom/android/server/SystemServer;']
        record = {'path': str(jar), 'sha256': hashlib.sha256(jar.read_bytes()).hexdigest(),
                  'defined_class_count': len(defined), 'selected_class_definitions': selected}
        inventory.append(record)
        for cls in classes:
            if 'L' + cls.replace('.', '/') + ';' not in defined:
                print('NOT_DEFINED', cls)
                continue
            output = OUT / (cls + '.java')
            if output.exists():
                continue
            args = [str(JADX), '-r', '-j', '2', '--single-class', cls,
                    '--single-class-output', str(output), str(jar)]
            result = subprocess.run(args, capture_output=True, timeout=240)
            (OUT / (cls + '.log')).write_bytes(result.stdout + result.stderr)
            print('DECOMPILED', cls, 'exit', result.returncode, 'exists', output.exists(), flush=True)
    (OUT / 'class-definitions.json').write_text(json.dumps(inventory, indent=2), encoding='utf-8')

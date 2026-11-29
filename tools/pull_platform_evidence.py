"""Pull exactly two firmware libraries for later ABI work; no device writes."""
from pathlib import Path
import hashlib
import json
import shlex
import subprocess
from adb_collect import ADB, device

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'research' / 'device-libs'
READELF = Path(r'D:\Android\Sdk\ndk\29.0.14206865\toolchains\llvm\prebuilt\windows-x86_64\bin\llvm-readelf.exe')
INPUTS = ['/system/lib/libhwui.so', '/apex/com.android.art/lib/libnativeloader.so']

if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    serial = device()
    records = []
    for path in INPUTS:
        local = OUT / Path(path).name
        result = subprocess.run([ADB, '-s', serial, 'exec-out', 'su -c ' + shlex.quote('cat ' + shlex.quote(path))],
                                capture_output=True, timeout=45, check=True)
        if not result.stdout.startswith(b'\x7fELF'):
            raise RuntimeError('Not an ELF: ' + path)
        local.write_bytes(result.stdout)
        record = {'device_path': path, 'file': local.name, 'bytes': len(result.stdout),
                  'sha256': hashlib.sha256(result.stdout).hexdigest()}
        records.append(record)
        elf = subprocess.run([str(READELF), '-h', '-d', '--dyn-syms', str(local)], capture_output=True, check=True)
        local.with_suffix('.readelf.txt').write_bytes(elf.stdout + elf.stderr)
        print(record)
    (OUT / 'identity.json').write_text(json.dumps(records, indent=2), encoding='utf-8')

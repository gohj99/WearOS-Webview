"""Capture exact device export metadata for CI. No firmware ELF is committed."""
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
from adb_collect import ADB, device
from elf_audit import inspect

ROOT = Path(__file__).resolve().parents[1]
READELF = Path(r'D:\Android\Sdk\ndk\29.0.14206865\toolchains\llvm\prebuilt\windows-x86_64\bin\llvm-readelf.exe')
SYSTEM = ['liblog', 'libandroidfw', 'libcutils', 'libhwui', 'libui', 'libutils', 'libvulkan', 'libc++', 'libbase']
PATHS = ['/system/lib/' + name + '.so' for name in SYSTEM] + [
    '/apex/com.android.art/lib/libnativeloader.so', '/apex/com.android.art/lib/libnativehelper.so',
    '/apex/com.android.runtime/lib/bionic/libc.so', '/apex/com.android.runtime/lib/bionic/libm.so',
    '/apex/com.android.runtime/lib/bionic/libdl.so']

if __name__ == '__main__':
    serial = device()
    def shell(command):
        return subprocess.check_output([ADB, '-s', serial, 'exec-out', 'su -c ' + shlex.quote(command)], timeout=45)
    fingerprint = shell('getprop ro.build.fingerprint').decode().strip()
    if fingerprint != 'samsung/fresh7ulxx/fresh7ul:16/BP2A.250325.020/L315FXXS3BZF4:user/release-keys':
        raise SystemExit('Unexpected firmware; do not overwrite the reviewed snapshot')
    out = ROOT / 'research' / 'device-libs'
    out.mkdir(exist_ok=True)
    libraries = {}
    for path in PATHS:
        local = out / Path(path).name
        raw = shell('cat ' + shlex.quote(path))
        if not raw.startswith(b'\x7fELF'):
            raise SystemExit('Missing or unreadable ELF: ' + path)
        local.write_bytes(raw)
        elf = inspect(local, READELF)
        # Only the exports, versions and exact file identity are needed in CI.
        elf.pop('imports')
        elf['device_path'] = path
        libraries[elf['soname']] = elf
        print(local.name, len(elf['exports']), flush=True)
    snapshot = {'firmware': {'fingerprint': fingerprint, 'model': 'SM-L315F', 'sdk': 36,
                            'abi': 'armeabi-v7a', 'page_size': 4096,
                            'framework_sha256': '4a193bf78b75a29d19fda1b6038759f0e4ec92f08e5dd923686199037d8dd5d5',
                            'services_sha256': '30d5efae122d3bbbf6779fa522b2fdd3c7539d7e7131d805501e2dc165353ef9'},
                'libraries': libraries,
                'limitation': 'Export metadata is a static ABI screen, not a layout or runtime compatibility proof.'}
    target = ROOT / 'config' / 'device-abi.json'
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(snapshot, sort_keys=True, indent=2), encoding='utf-8')

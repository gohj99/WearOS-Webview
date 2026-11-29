"""Inventory standalone APK class definitions and native ELF dependencies."""
from pathlib import Path
import hashlib
import json
import struct
import zipfile
from analyze_firmware import class_defs

ROOT = Path(__file__).resolve().parents[1]
APK = ROOT / 'downloads' / 'aosp-webview-134.0.6998.39-arm-TEST-ONLY.apk'

def inspect_elf(data):
    if data[:6] != b'\x7fELF\x01\x01':
        raise ValueError('Expected ELF32 little endian')
    machine = struct.unpack_from('<H', data, 18)[0]
    phoff = struct.unpack_from('<I', data, 28)[0]
    phsize, phnum = struct.unpack_from('<HH', data, 42)
    segments = [struct.unpack_from('<8I', data, phoff + idx * phsize) for idx in range(phnum)]
    dynamic = next(x for x in segments if x[0] == 2)
    entries = []
    for pos in range(dynamic[1], dynamic[1] + dynamic[4], 8):
        tag, value = struct.unpack_from('<II', data, pos)
        if tag == 0:
            break
        entries.append((tag, value))
    strva = next(v for k, v in entries if k == 5)
    segment = next(s for s in segments if s[0] == 1 and s[2] <= strva < s[2] + s[4])
    stroff = segment[1] + strva - segment[2]
    def cstr(pos):
        return data[pos:data.index(b'\0', pos)].decode('ascii')
    return {'class': 'ELF32', 'machine': machine,
            'needed': [cstr(stroff + v) for k, v in entries if k == 1],
            'platform_support_name_literal': b'libwebviewchromium_plat_support.so\0' in data,
            'sha256': hashlib.sha256(data).hexdigest()}

if __name__ == '__main__':
    with zipfile.ZipFile(APK) as archive:
        names = archive.namelist()
        defined = [cls for name in names if name.endswith('.dex') for cls in class_defs(archive.read(name))]
        factories = [x for x in defined if 'WebViewChromiumFactoryProvider' in x]
        libs = []
        for item in archive.infolist():
            if item.filename.startswith('lib/') and item.filename.endswith('.so'):
                lib = inspect_elf(archive.read(item))
                lib.update({'member': item.filename, 'uncompressed_bytes': item.file_size,
                            'zip_compression': item.compress_type})
                libs.append(lib)
        report = {'apk_sha256': hashlib.sha256(APK.read_bytes()).hexdigest(),
                  'defined_class_count': len(defined), 'factory_class_definitions': factories,
                  'native_libraries': libs, 'split_metadata_files': [x for x in names if 'split' in x.lower()]}
    (ROOT / 'research' / 'apk-static.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))

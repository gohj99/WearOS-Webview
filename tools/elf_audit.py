"""Read llvm-readelf output and compare ARM32 imports to a device ABI snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

def inspect(path, readelf='llvm-readelf', bits=32):
    path = Path(path)
    raw = path.read_bytes()
    expected_class, expected_machine = (1, 40) if bits == 32 else (2, 183)
    if len(raw)<20 or raw[:4] != b'\x7fELF' or raw[4:6] != bytes([expected_class,1]) or int.from_bytes(raw[18:20], 'little') != expected_machine:
        raise ValueError(f'{path.name}: expected little-endian ARM ELF{bits}')
    text = subprocess.check_output([str(readelf), '--wide', '-d', '--dyn-syms', str(path)], text=True)
    exports, imports = {}, []
    for line in text.splitlines():
        cols = line.split()
        if len(cols) < 8 or not cols[0].rstrip(':').isdigit() or not cols[0].endswith(':'):
            continue
        if cols[4] not in ('GLOBAL', 'WEAK'):
            continue
        full = cols[7]
        base = full.split('@')[0]
        version = full.split('@')[-1] if '@' in full else None
        if cols[6] == 'UND':
            imports.append({'name': base, 'version': version, 'weak': cols[4] == 'WEAK'})
        elif cols[5] in ('DEFAULT', 'PROTECTED'):
            entry = exports.setdefault(base, {'versions': [], 'unversioned': False})
            if version and version not in entry['versions']:
                entry['versions'].append(version)
            if not version or '@@' in full:
                entry['unversioned'] = True
    sonames = re.findall(r'\(SONAME\).*?\[([^]]+)\]', text)
    return {'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw),
            'elf_class': bits, 'machine': 'ARM' if bits==32 else 'AArch64', 'soname': sonames[0] if sonames else path.name,
            'needed': re.findall(r'\(NEEDED\).*?\[([^]]+)\]', text),
            'exports': exports, 'imports': imports}

def audit(built, baseline):
    libraries = baseline['libraries']
    errors, weak_unresolved = [], []
    for name, elf in built.items():
        if elf['soname'] != name:
            errors.append(f'{name}: wrong SONAME {elf["soname"]}')
        if 'JNI_OnLoad' not in elf['exports']:
            errors.append(f'{name}: missing JNI_OnLoad')
        for dep in elf['needed']:
            if dep not in libraries and dep not in built:
                errors.append(f'{name}: dependency absent from device snapshot: {dep}')
        providers = [built.get(dep, libraries.get(dep)) for dep in elf['needed']]
        providers = [x for x in providers if x is not None] + [elf]
        for imp in elf['imports']:
            found = False
            for provider in providers:
                candidate = provider['exports'].get(imp['name'])
                if candidate and (imp['version'] in candidate['versions'] if imp['version'] else candidate['unversioned']):
                    found = True
                    break
            if not found:
                issue = f'{name}: unresolved {imp["name"]}' + ('@' + imp['version'] if imp['version'] else '')
                (weak_unresolved if imp['weak'] else errors).append(issue)
    return {'passed': not errors, 'errors': errors, 'unresolved_weak_imports': weak_unresolved,
            'limitation': 'Symbol/version agreement does not prove private struct layout, JNI semantics, SELinux access or successful rendering.'}

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--readelf', default='llvm-readelf')
    parser.add_argument('--baseline', required=True, type=Path)
    parser.add_argument('--native-dir', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    baseline = json.loads(args.baseline.read_text(encoding='utf-8'))
    names = ['libwebviewchromium_loader.so', 'libwebviewchromium_plat_support.so']
    built = {name: inspect(args.native_dir / name, args.readelf) for name in names}
    result = audit(built, baseline)
    result['built'] = built
    result['firmware'] = baseline['firmware']
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True), encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k != 'built'}, indent=2))
    raise SystemExit(0 if result['passed'] else 1)

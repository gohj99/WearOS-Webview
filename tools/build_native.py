"""Cross-build two bridge libraries and a linker probe for both ARM ABIs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from elf_audit import inspect

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / 'config/build-lock.json').read_text())
ABIS = {'armeabi-v7a': ('armv7a-linux-androideabi35', 32),
        'arm64-v8a': ('aarch64-linux-android35', 64)}
DEPS = ['libdl.so', 'liblog.so', 'libnativeloader.so', 'libhwui.so', 'libutils.so',
        'libnativewindow.so', 'libc++.so']

def run(args):
    subprocess.run([str(x) for x in args], check=True)

def build(src, ndk, out):
    host = 'windows-x86_64' if os.name == 'nt' else 'linux-x86_64'
    suffix = '.exe' if os.name == 'nt' else ''
    toolchain = ndk / 'toolchains/llvm/prebuilt' / host
    clang = toolchain / ('bin/clang++' + suffix)
    readelf = toolchain / ('bin/llvm-readelf' + suffix)
    base = src / 'frameworks_base'
    includes = [src/'compat-include', ROOT/'native', base/'native/webview/plat_support',
                base/'libs/hwui', base/'libs/hwui/hwui', base/'libs/hwui/private',
                src/'system_core/libutils/include', src/'system_core/libcutils/include',
                src/'system_logging/liblog/include', src/'system_libbase/include',
                src/'libnativehelper/include', src/'libnativehelper/include_jni',
                src/'art/libnativeloader/include', src/'skia', src/'skia/include/core',
                src/'skia/include/utils', src/'skia/src/core', src/'skia/src/utils',
                src/'skia/include/private', src/'skia/include/effects']
    report = {'passed': True, 'scope': 'build/ELF format only; target-device ABI is checked during installation', 'abis': {}}
    for abi, (target, bits) in ABIS.items():
        dest = out / abi
        dest.mkdir(parents=True, exist_ok=True)
        stubs = dest / 'link-only'
        stubs.mkdir(exist_ok=True)
        empty = stubs / 'empty.c'
        empty.write_text('void wear_link_only_stub(void) {}\n')
        common = [clang, '--target='+target, '--sysroot='+str(toolchain/'sysroot'),
                  '-fuse-ld=lld', '-fPIC', '-O2', '-fno-exceptions', '-fno-rtti',
                  '-Wl,-z,max-page-size=16384']
        # Link-only SONAMEs; no stub is installed or packaged. Device RTLD_NOW
        # preflight must resolve every actual import before installation.
        for dep in DEPS:
            run(common + ['-x', 'c', '-shared', '-nostdlib', '-Wl,-soname,'+dep, empty, '-o', stubs/dep])
        inc = ['-I'+str(p) for p in includes]
        link = ['-nostdlib++', '-shared', '-Wl,--unresolved-symbols=ignore-all',
                '-Wl,--no-as-needed', '-L'+str(stubs)]
        loader_deps = ['libdl.so', 'liblog.so', 'libnativeloader.so', 'libc++.so']
        plat_deps = ['libhwui.so', 'libutils.so', 'liblog.so', 'libnativewindow.so', 'libc++.so']
        sources = base / 'native/webview/plat_support'
        work = dest / 'sources'
        work.mkdir(exist_ok=True)
        for f in sources.iterdir():
            if f.suffix in ('.cpp', '.h'): shutil.copy2(f, work/f.name)
        for name in ['graphic_buffer_impl.h', 'graphic_buffer_impl.cpp']:
            shutil.copy2(ROOT/'native'/name, work/name)
        targets = {
            'libwebviewchromium_loader.so': ([base/'native/webview/loader/loader.cpp'], loader_deps),
            'libwebviewchromium_plat_support.so': (sorted(work.glob('*.cpp')), plat_deps),
        }
        built = {}
        for name, (files, deps) in targets.items():
            run(common + ['-std=c++20', '-Wno-unused-parameter', '-Wno-deprecated-declarations'] + inc +
                files + link + ['-l:'+d for d in deps] + ['-Wl,-soname,'+name, '-o', dest/name])
            elf = inspect(dest/name, readelf, bits=bits)
            if elf['soname'] != name or 'JNI_OnLoad' not in elf['exports']:
                raise RuntimeError('Invalid bridge export/SONAME: '+name)
            if any(d not in deps+['libc.so','libm.so','libdl.so'] for d in elf['needed']):
                raise RuntimeError('Unexpected runtime dependency: '+str(elf['needed']))
            built[name] = elf
        run(common + ['-std=c++17', '-nostdlib++', ROOT/'native/link_probe.cpp', '-ldl', '-o', dest/'link-probe'])
        report['abis'][abi] = built
    (out/'elf-audit.json').write_text(json.dumps(report, indent=2, sort_keys=True), encoding='utf-8')
    shutil.copy2(src/'minimal-source-manifest.json', out/'minimal-source-manifest.json')
    licenses = out/'licenses'
    licenses.mkdir(exist_ok=True)
    for source, name in [(base/'NOTICE','frameworks-base-NOTICE'),
                         (base/'native/webview/plat_support/LICENSE','plat-support-LICENSE'),
                         (src/'skia/LICENSE','skia-LICENSE')]:
        if source.is_file(): shutil.copy2(source, licenses/name)
    files = [p for abi in ABIS for p in (out/abi).iterdir() if p.name in
             ['link-probe','libwebviewchromium_loader.so','libwebviewchromium_plat_support.so']]
    files += [out/'elf-audit.json',out/'minimal-source-manifest.json']
    provenance = {'build_lock': LOCK, 'runtime_compatibility': 'UNTESTED; installation preflight required',
                  'files': {p.relative_to(out).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
    (out/'provenance.json').write_text(json.dumps(provenance,indent=2,sort_keys=True),encoding='utf-8')

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--sources', required=True, type=Path)
    p.add_argument('--ndk', required=True, type=Path)
    p.add_argument('--output', default=ROOT/'native-out', type=Path)
    a = p.parse_args()
    build(a.sources,a.ndk,a.output)

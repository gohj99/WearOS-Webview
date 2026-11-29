"""Fetch the Android 16 bridge/header closure, without a platform build."""
import argparse
import hashlib
import json
from pathlib import Path
import posixpath
import subprocess

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / 'config/build-lock.json').read_text(encoding='utf-8'))
SPECS = {
    'frameworks_base': ['/NOTICE', '/native/webview/loader/**', '/native/webview/plat_support/**', '/libs/hwui/**'],
    'frameworks_native': ['/include/**', '/libs/nativewindow/include/**'],
    'system_core': ['/libutils/**', '/libcutils/include/**'],
    'system_logging': ['/liblog/include/**'],
    'system_libbase': ['/include/**'],
    'libnativehelper': ['/include/**', '/include_jni/**'],
    'art': ['/libnativeloader/include/**'],
    'skia': ['/LICENSE', '/include/**', '/src/**', '/modules/skcms/**'],
}

def run(args, cwd=None):
    return subprocess.run(args, cwd=cwd, check=True)

def materialize(repo, commit, relative, output_root):
    """Resolve Git symlinks on hosts whose checkout cannot materialize them."""
    path = relative
    seen = set()
    while True:
        if path in seen:
            raise RuntimeError('Symlink cycle: ' + path)
        seen.add(path)
        entry = subprocess.check_output(['git', 'ls-tree', commit, '--', path], cwd=repo, text=True).split()
        if not entry:
            raise RuntimeError('Missing upstream header: ' + path)
        data = subprocess.check_output(['git', 'show', f'{commit}:{path}'], cwd=repo)
        if entry[0] != '120000':
            break
        path = posixpath.normpath(posixpath.join(posixpath.dirname(path), data.decode().strip()))
    target = output_root / Path(relative).name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)

def fetch(root):
    root.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for name, patterns in SPECS.items():
        repo = root / name
        url = LOCK['minimal_source_repos'][name]
        if not (repo / '.git').is_dir():
            run(['git', 'clone', '--filter=blob:none', '--no-checkout', '--depth=1',
                 '--branch', LOCK['aosp_ref'], url, str(repo)])
        run(['git', 'fetch', '--depth=1', 'origin', f'refs/tags/{LOCK["aosp_ref"]}:refs/tags/{LOCK["aosp_ref"]}'], repo)
        commit = subprocess.check_output(['git', 'rev-parse', f'refs/tags/{LOCK["aosp_ref"]}^{{commit}}'], cwd=repo, text=True).strip()
        run(['git', 'sparse-checkout', 'set', '--no-cone', *patterns], repo)
        run(['git', '-c', 'advice.detachedHead=false', 'checkout', '--force', commit], repo)
        manifest[name] = {'url': url, 'ref': LOCK['aosp_ref'], 'commit': commit, 'patterns': patterns}
    compat = root / 'compat-include'
    # These are the real AOSP headers, including RefBase/sp; no replacement
    # GraphicBuffer, std::string or abbreviated Canvas vtable is generated.
    for name in ['Errors.h', 'StrongPointer.h', 'Functor.h', 'RefBase.h', 'LightRefBase.h', 'TypeHelpers.h']:
        materialize(root / 'system_core', manifest['system_core']['commit'],
                    'libutils/include/utils/' + name, compat / 'utils')
    # Only this static member is used. Include the COMPLETE pinned Canvas class
    # so captureCanvasState dispatches to the correct AOSP virtual slot.
    compat.mkdir(parents=True, exist_ok=True)
    (compat / 'GraphicsJNI.h').write_text('''#pragma once
#include <jni.h>
#include <hwui/Canvas.h>
class GraphicsJNI {
 public:
  static android::Canvas* getNativeCanvas(JNIEnv*, jobject);
};
''', encoding='utf-8')
    canvas = root / 'frameworks_base/libs/hwui/hwui/Canvas.h'
    text = canvas.read_text(encoding='utf-8')
    needle = '#include <androidfw/ResourceTypes.h>'
    if text.count(needle) != 1:
        raise RuntimeError('Canvas header changed; review its declarations')
    # Canvas only takes a pointer to this type. Forward declaration avoids
    # importing the unused resource parser and IncFS build dependencies.
    canvas.write_text(text.replace(needle, 'namespace android { struct Res_png_9patch; }'), encoding='utf-8')
    config = root / 'skia/include/config/SkUserConfig.h'
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text('// Use upstream Skia defaults.\n', encoding='utf-8')
    manifest['local_changes'] = {
        'Canvas.h': 'Forward-declare Res_png_9patch; class body and vtable remain upstream',
        'graphic_buffer_impl': 'NDK AHardwareBuffer adapter; no allocation of a private GraphicBuffer class',
        'adapter_sha256': hashlib.sha256((ROOT / 'native/graphic_buffer_impl.cpp').read_bytes()).hexdigest(),
    }
    (root / 'minimal-source-manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--ref', required=True)
    args = parser.parse_args()
    if args.ref != LOCK['minimal_ndk']:
        raise SystemExit('Unexpected NDK version')
    fetch(args.root)

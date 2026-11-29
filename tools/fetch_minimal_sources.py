"""Sparse-check out only the source/header closure needed by WebView bridges."""
import argparse
import json
from pathlib import Path
import subprocess
import posixpath

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / 'config' / 'build-lock.json').read_text(encoding='utf-8'))
SPECS = {
    'frameworks_base': ['/NOTICE', '/native/webview/loader/**', '/native/webview/plat_support/**', '/libs/hwui/**', '/libs/androidfw/**'],
    'frameworks_native': ['/include/**', '/libs/nativebase/include/**', '/libs/nativewindow/include/**', '/libs/ui/include/**', '/libs/arect/**'],
    'system_core': ['/libutils/include/**', '/libutils/include/utils/Errors.h', '/libcutils/include/**'],
    'system_logging': ['/liblog/include/**'],
    'system_libbase': ['/include/**'],
    'libnativehelper': ['/include/**', '/include_jni/**'],
    'art': ['/libnativeloader/**'],
    'skia': ['/LICENSE', '/include/**', '/src/**', '/modules/skcms/**'],
}
def run(args, cwd=None): subprocess.run(args, cwd=cwd, check=True)

def materialize(repo, commit, relative, output_root=None):
    if output_root:
        target = output_root / Path(relative).name
    else:
        target = (output_root or repo) / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    candidates = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', commit], cwd=repo, text=True).splitlines()
    name = Path(relative).name
    actual = next((x for x in candidates if x == relative), None)
    if actual is None and relative.startswith('libutils/include/utils/'):
        actual = next((x for x in candidates if x == 'libutils/binder/include/utils/' + name), None)
    if actual is None:
        actual = next((x for x in candidates if x.endswith('/' + name)), None)
    if actual is None:
        raise RuntimeError(f'Header missing from {repo}: {relative}')
    def blob(path, seen):
        if path in seen:
            raise RuntimeError('Symlink cycle: ' + path)
        seen.add(path)
        mode = subprocess.check_output(['git', 'ls-tree', commit, '--', path], cwd=repo, text=True).split()[0]
        data = subprocess.check_output(['git', 'show', f'{commit}:{path}'], cwd=repo)
        if mode == '120000':
            link = data.decode('utf-8').strip()
            parent = str(Path(path).parent)
            linked = posixpath.normpath(posixpath.join(parent, link))
            return blob(linked, seen)
        return data
    target.write_bytes(blob(actual, set()))
    if not target.is_file():
        raise RuntimeError(f'Failed to materialize {target}')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--root', type=Path, required=True); parser.add_argument('--ref', required=True); args = parser.parse_args()
    if args.ref != LOCK['minimal_ndk']: raise SystemExit('NDK version is not the locked minimal build version')
    args.root.mkdir(parents=True, exist_ok=True); manifest = {}
    for name, patterns in SPECS.items():
        path = args.root / name; url = LOCK['minimal_source_repos'][name]
        if not (path / '.git').is_dir():
            run(['git', 'clone', '--filter=blob:none', '--no-checkout', url, str(path)])
        run(['git', 'fetch', '--depth=1', 'origin', f'refs/tags/{LOCK["aosp_ref"]}:refs/tags/{LOCK["aosp_ref"]}'], cwd=path)
        commit = subprocess.check_output(['git', 'rev-parse', f'refs/tags/{LOCK["aosp_ref"]}^{{commit}}'], cwd=path, text=True).strip()
        run(['git', 'sparse-checkout', 'set', '--no-cone', *patterns], cwd=path); run(['git', 'checkout', '--force', commit], cwd=path)
        manifest[name] = {'url': url, 'ref': LOCK['aosp_ref'], 'commit': commit, 'patterns': patterns}
    # These headers are included by public utils headers; materialize them after
    # sparse checkout of every repo so no later index operation can hide them.
    core = args.root / 'system_core'
    compat = args.root / 'compat-include'
    compat.mkdir(parents=True, exist_ok=True)
    core_commit = manifest['system_core']['commit']
    base = args.root / 'frameworks_base'
    base_commit = manifest['frameworks_base']['commit']
    for header in ['libutils/include/utils/Errors.h', 'libutils/include/utils/StrongPointer.h',
                   'libutils/include/utils/Functor.h', 'libutils/include/utils/Flattenable.h',
                   'libutils/include/utils/RefBase.h', 'libutils/include/utils/LightRefBase.h',
                   'libutils/include/utils/TypeHelpers.h']:
        materialize(core, core_commit, header, compat / 'utils')
    for header in ['libutils/include/utils/Vector.h', 'libutils/include/utils/VectorImpl.h', 'libutils/include/utils/KeyedVector.h', 'libutils/include/utils/SortedVector.h']:
        materialize(core, core_commit, header, compat / 'utils')
    native = args.root / 'frameworks_native'
    native_commit = manifest['frameworks_native']['commit']
    materialize(native, native_commit, 'libs/nativebase/include/nativebase/nativebase.h', compat / 'nativebase')
    materialize(core, core_commit, 'libutils/include/utils/String8.h', compat / 'utils')
    materialize(core, core_commit, 'libutils/include/utils/Unicode.h', compat / 'utils')
    system = compat / 'system'
    system.mkdir(parents=True, exist_ok=True)
    (system / 'graphics-base.h').write_text('''#pragma once\n#include <stdint.h>\ntypedef int32_t android_dataspace;\ntypedef int32_t android_transform_t;\n''', encoding='utf-8')
    ui = compat / 'ui'
    ui.mkdir(parents=True, exist_ok=True)
    # The Android 16 ABI exposes the simple lock overload; normalize the
    # compact declaration below after writing it so the linker sees that ABI.
    (ui / 'GraphicBuffer.h').write_text('''#pragma once\n#include <stdint.h>\n#include <utils/Errors.h>\nnamespace android {\ntemplate <typename T> class sp { T* value_ = nullptr; public: sp() = default; explicit sp(T* value) : value_(value) {} T* operator->() const { return value_; } };\nstatic constexpr int PIXEL_FORMAT_RGBA_8888 = 1;\nstruct Rect { int left; int top; int right; int bottom; };\nclass GraphicBuffer {\n public:\n  static constexpr int USAGE_HW_TEXTURE = 0x00000100;\n  static constexpr int USAGE_SW_READ_OFTEN = 0x00000003;\n  static constexpr int USAGE_SW_WRITE_OFTEN = 0x00000030;\n  GraphicBuffer(uint32_t, uint32_t, int, uint32_t, uint64_t);\n  GraphicBuffer(uint32_t w, uint32_t h, int format, uint64_t usage)\n      : GraphicBuffer(w, h, format, 1, usage) {}\n  status_t initCheck() const;\n  status_t lock(uint32_t, const Rect&, void**, int32_t*, int32_t*);\n  status_t lock(int usage, void** vaddr) {\n    Rect rect{0, 0, 0, 0};\n    return lock(static_cast<uint32_t>(usage), rect, vaddr, nullptr, nullptr);\n  }\n  status_t unlock();\n  void* getNativeBuffer() const;\n  uint32_t getStride() const { return 0; }\n};\n}\n''', encoding='utf-8')
    graphic_buffer = ui / 'GraphicBuffer.h'
    graphic_text = graphic_buffer.read_text(encoding='utf-8')
    graphic_text = graphic_text.replace(
        '#include <stdint.h>',
        '#include <stdint.h>\nnamespace std { inline namespace __1 {\n'
        'template <typename T> struct char_traits {};\n'
        'template <typename T> struct allocator {};\n'
        'template <typename C, typename T = char_traits<C>, typename A = allocator<C>>\n'
        'class basic_string { unsigned char data_[24]{}; public:\n'
        '  basic_string() = default; explicit basic_string(const C*) {}\n'
        '  ~basic_string() = default; };\n} }')
    graphic_text = graphic_text.replace(
        'GraphicBuffer(uint32_t, uint32_t, int, uint32_t, uint64_t);',
        'GraphicBuffer(uint32_t, uint32_t, int, uint32_t, uint64_t, '
        'std::__1::basic_string<char>);')
    graphic_text = graphic_text.replace(
        ': GraphicBuffer(w, h, format, 1, usage) {}',
        ': GraphicBuffer(w, h, format, 1, usage, '
        'std::__1::basic_string<char>()) {}')
    graphic_text = graphic_text.replace(
        'status_t lock(uint32_t, const Rect&, void**, int32_t*, int32_t*);',
        'status_t lock(uint32_t, void**, int32_t*, int32_t*);')
    graphic_text = graphic_text.replace(
        '    Rect rect{0, 0, 0, 0};\n    return lock(static_cast<uint32_t>(usage), rect, vaddr, nullptr, nullptr);',
        '    return lock(static_cast<uint32_t>(usage), vaddr, nullptr, nullptr);')
    graphic_buffer.write_text(graphic_text, encoding='utf-8')
    (compat / 'GraphicsJNI.h').write_text('''#pragma once\n#include <jni.h>\nclass SkCanvasState;\nnamespace android {\nclass Canvas {\n public:\n  virtual ~Canvas() = default;\n  virtual SkCanvasState* captureCanvasState() const { return nullptr; }\n};\n}\nclass GraphicsJNI {\n public:\n  static android::Canvas* getNativeCanvas(JNIEnv*, jobject);\n};\n''', encoding='utf-8')
    # Asset.h references this IncFS pointer wrapper only in declarations. The
    # Android 16 source closure does not ship a standalone public header at the
    # old path, so provide the minimal declaration needed by this bridge build.
    util = compat / 'util'
    util.mkdir(parents=True, exist_ok=True)
    (util / 'map_ptr.h').write_text('''#pragma once\nnamespace incfs {\nclass IncFsFileMap {};\ntemplate <typename T> class map_ptr {\n public:\n  map_ptr() = default;\n  map_ptr(const map_ptr&) = default;\n  map_ptr& operator=(const map_ptr&) = default;\n  T* get() const { return nullptr; }\n  explicit operator bool() const { return false; }\n};\n}\n''', encoding='utf-8')
    for header in ['libs/androidfw/include/androidfw/ResourceTypes.h', 'libs/androidfw/include/androidfw/Asset.h', 'libs/androidfw/include/androidfw/LocaleData.h', 'libs/androidfw/include/androidfw/StringPiece.h']:
        materialize(base, base_commit, header, compat / 'androidfw')
    (compat / 'androidfw' / 'Errors.h').write_text('#pragma once\n#include <utils/Errors.h>\n', encoding='utf-8')
    hardware = compat / 'hardware'
    hardware.mkdir(parents=True, exist_ok=True)
    (hardware / 'hardware.h').write_text('''#pragma once\n#define HAL_PIXEL_FORMAT_RGBA_8888 1\n#define HAL_PIXEL_FORMAT_RGBX_8888 2\n#define HAL_PIXEL_FORMAT_RGB_888 3\n#define HAL_PIXEL_FORMAT_RGB_565 4\n#define HAL_PIXEL_FORMAT_BGRA_8888 5\n#define HAL_PIXEL_FORMAT_RGBA_FP16 22\n#define HAL_PIXEL_FORMAT_RGBA_1010102 43\ntypedef struct hw_module_t hw_module_t;\ntypedef struct hw_device_t hw_device_t;\n''', encoding='utf-8')
    # Skia expects this generated build-config header; the WebView bridge only
    # needs the upstream defaults, so an empty file is the correct minimal value.
    skia_config = args.root / 'skia' / 'include' / 'config' / 'SkUserConfig.h'
    skia_config.parent.mkdir(parents=True, exist_ok=True)
    skia_config.write_text('// Minimal bridge build: use Skia defaults.\n', encoding='utf-8')
    (args.root / 'minimal-source-manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding='utf-8')
    print(json.dumps(manifest, indent=2))

#!/usr/bin/env bash
# Build only the two WebView bridge libraries. This does not run repo/Soong.
set -euo pipefail
REPO_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
SRC_ROOT=${GW7_MINIMAL_SRC_DIR:-"${RUNNER_TEMP:-/tmp}/gw7-webview-minimal-src"}
OUT_DIR="$REPO_ROOT/native-out"
BUILD_JOBS=${GW7_BUILD_JOBS:-2}
NDK_VERSION=${GW7_NDK_VERSION:-28.2.13676358}
case "$BUILD_JOBS" in ''|*[!0-9]*) echo 'GW7_BUILD_JOBS must be numeric' >&2; exit 2;; esac
(( BUILD_JOBS >= 1 && BUILD_JOBS <= 8 )) || exit 2
[[ "$SRC_ROOT" = /* && "$SRC_ROOT" != / ]] || { echo 'Use a dedicated absolute source directory' >&2; exit 2; }
for tool in git python3 clang++; do command -v "$tool" >/dev/null || { echo "Missing host tool: $tool" >&2; exit 2; }; done
[[ -n "${ANDROID_NDK_HOME:-}" && -x "$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin/clang++" ]] || { echo 'ANDROID_NDK_HOME must point to the installed Linux NDK.' >&2; exit 2; }
python3 "$REPO_ROOT/tools/fetch_minimal_sources.py" --root "$SRC_ROOT" --ref "$NDK_VERSION"
rm -rf "$OUT_DIR/minimal-build" "$OUT_DIR/licenses"
mkdir -p "$OUT_DIR/minimal-build" "$OUT_DIR/licenses"
BASE="$SRC_ROOT/frameworks_base"; NATIVE="$SRC_ROOT/frameworks_native"; CORE="$SRC_ROOT/system_core"; LOGGING="$SRC_ROOT/system_logging"; LIBBASE="$SRC_ROOT/system_libbase"; HELPER="$SRC_ROOT/libnativehelper"; ART="$SRC_ROOT/art"; SKIA="$SRC_ROOT/skia"
CLANG="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin/clang++"; READELF="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-readelf"; SYSROOT="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/sysroot"
PLATFORM_LIB="$ANDROID_SDK_ROOT/platforms/android-35/arch-arm/usr/lib"
NDK_CXX_LIB="$ANDROID_NDK_HOME/sources/cxx-stl/llvm-libc++/libs/armeabi-v7a"
STUB_DIR="$OUT_DIR/minimal-build/link-stubs"; mkdir -p "$STUB_DIR"
STUB_SRC="$STUB_DIR/empty.c"; printf 'void gw7_link_stub(void) {}\n' > "$STUB_SRC"
for lib in libdl.so liblog.so libnativeloader.so libandroidfw.so libcutils.so libhwui.so libnativehelper.so libui.so libutils.so libvulkan.so libc++.so; do
  "$CLANG" --target=armv7a-linux-androideabi35 --sysroot="$SYSROOT" -x c -fPIC -shared -nostdlib -nodefaultlibs -nostartfiles \
    -Wl,-soname,"$lib" "$STUB_SRC" -o "$STUB_DIR/$lib"
done
COMMON=(--target=armv7a-linux-androideabi35 --sysroot="$SYSROOT" -std=c++20 -fPIC -fno-exceptions -fno-rtti -nostdlib++ -shared -fuse-ld=lld -O2 -Wno-unused-parameter -Wno-deprecated-declarations -L"$PLATFORM_LIB" -L"$NDK_CXX_LIB")
INCLUDES=(-I"$SRC_ROOT/compat-include" -I"$BASE/native/webview/plat_support" -I"$BASE/libs/hwui/jni" -I"$BASE/libs/hwui" -I"$BASE/libs/hwui/hwui" -I"$BASE/libs/hwui/private" -I"$BASE/libs/hwui/apex/include" -I"$NATIVE/include" -I"$NATIVE/libs/nativewindow/include" -I"$NATIVE/libs/ui/include" -I"$CORE/libutils/include" -I"$CORE/libcutils/include" -I"$LOGGING/liblog/include" -I"$LIBBASE/include" -I"$HELPER/include" -I"$HELPER/include_jni" -I"$ART/libnativeloader/include" -I"$SKIA" -I"$SKIA/include" -I"$SKIA/include/core" -I"$SKIA/include/utils" -I"$SKIA/include/private" -I"$SKIA/src/core" -I"$SKIA/src/utils" -I"$SKIA/src/codec" -I"$SKIA/src/image" -I"$SKIA/src/gpu" -I"$SKIA/src/shaders")
LINK=(-Wl,--unresolved-symbols=ignore-all -Wl,--no-rosegment -Wl,--no-as-needed -L"$STUB_DIR" -l:libdl.so -l:liblog.so -l:libnativeloader.so -l:libandroidfw.so -l:libcutils.so -l:libhwui.so -l:libnativehelper.so -l:libui.so -l:libutils.so -l:libvulkan.so -l:libc++.so)
"$CLANG" "${COMMON[@]}" "${INCLUDES[@]}" -Wl,-soname,libwebviewchromium_loader.so "$BASE/native/webview/loader/loader.cpp" "${LINK[@]}" -o "$OUT_DIR/libwebviewchromium_loader.so"
mapfile -t PLAT_SRCS < <(find "$BASE/native/webview/plat_support" -maxdepth 1 -type f -name '*.cpp' | sort)
"$CLANG" "${COMMON[@]}" "${INCLUDES[@]}" -Wl,-soname,libwebviewchromium_plat_support.so "${PLAT_SRCS[@]}" "${LINK[@]}" -o "$OUT_DIR/libwebviewchromium_plat_support.so"
for name in libwebviewchromium_loader.so libwebviewchromium_plat_support.so; do "$READELF" -h -d --dyn-syms "$OUT_DIR/$name" > "$OUT_DIR/$name.readelf.txt"; done
python3 "$REPO_ROOT/tools/elf_audit.py" --readelf "$READELF" --baseline "$REPO_ROOT/config/device-abi.json" --native-dir "$OUT_DIR" --output "$OUT_DIR/elf-audit.json"
cp "$SRC_ROOT/minimal-source-manifest.json" "$OUT_DIR/minimal-source-manifest.json"
python3 "$REPO_ROOT/tools/write_provenance.py" --minimal-root "$SRC_ROOT" --output "$OUT_DIR/provenance.json"
cp "$BASE/NOTICE" "$OUT_DIR/licenses/frameworks-base-NOTICE" 2>/dev/null || true
cp "$BASE/native/webview/plat_support/LICENSE" "$OUT_DIR/licenses/plat-support-LICENSE"
cp "$SKIA/LICENSE" "$OUT_DIR/licenses/skia-LICENSE" 2>/dev/null || true
echo 'Built both ARM32 libraries with a sparse Android source closure; no complete AOSP tree was synchronized.'

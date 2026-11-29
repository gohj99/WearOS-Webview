#!/usr/bin/env bash
# Full platform build: these libraries use private hwui/ART APIs, not the NDK API.
set -euo pipefail
REPO_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
AOSP_DIR=${GW7_AOSP_DIR:-"${RUNNER_TEMP:-/tmp}/gw7-webview-aosp"}
BUILD_JOBS=${GW7_BUILD_JOBS:-8}
case "$BUILD_JOBS" in ''|*[!0-9]*) echo 'GW7_BUILD_JOBS must be a positive integer' >&2; exit 2;; esac
(( BUILD_JOBS >= 1 && BUILD_JOBS <= 64 )) || exit 2
[[ "$AOSP_DIR" = /* && "$AOSP_DIR" != / ]] || { echo 'Use a dedicated absolute AOSP directory' >&2; exit 2; }
for tool in git repo python3 make ninja flock curl unzip zip; do
  command -v "$tool" >/dev/null || { echo "Missing host tool: $tool" >&2; exit 2; }
done
mkdir -p "$AOSP_DIR" "$REPO_ROOT/native-out"
exec 9>"$AOSP_DIR/.gw7-build.lock"
flock -n 9 || { echo 'Another build owns this AOSP directory' >&2; exit 2; }
readarray -t LOCK < <(python3 - "$REPO_ROOT/config/build-lock.json" <<'PY'
import json, re, sys
x=json.load(open(sys.argv[1]))
assert re.fullmatch(r'android-16\.0\.0_r[0-9]+', x['aosp_ref'])
assert x['lunch_target'] == 'aosp_arm-trunk_staging-user'
print(x['aosp_manifest_url']); print(x['aosp_ref']); print(x['lunch_target'])
PY
)
[[ ${#LOCK[@]} = 3 ]] || exit 2
free_kib=$(df -Pk "$AOSP_DIR" | awk 'NR==2 {print $4}')
mem_kib=$(awk '/MemTotal/ {print $2}' /proc/meminfo)
required_kib=$((400 * 1024 * 1024))
if [[ -d "$AOSP_DIR/.repo" ]]; then required_kib=$((120 * 1024 * 1024)); fi
(( free_kib >= required_kib )) || { echo "AOSP needs at least $((required_kib / 1024 / 1024)) GiB free here. A standard small hosted runner is insufficient." >&2; exit 2; }
(( mem_kib >= 28 * 1024 * 1024 )) || { echo 'AOSP/Soong needs a runner with at least 32 GiB nominal RAM; 64 GiB recommended.' >&2; exit 2; }
cd "$AOSP_DIR"
# Supply build-only Git identity through this process, leaving host config alone.
export GIT_CONFIG_COUNT=2
export GIT_CONFIG_KEY_0=user.name GIT_CONFIG_VALUE_0='GW7 WebView CI'
export GIT_CONFIG_KEY_1=user.email GIT_CONFIG_VALUE_1='gw7-webview-ci@users.noreply.github.com'
repo init -u "${LOCK[0]}" -b "${LOCK[1]}" --depth=1 --no-clone-bundle
repo sync -c -j "$BUILD_JOBS" --no-tags --no-clone-bundle --fail-fast
repo forall -c 'test -z "$(git status --porcelain --untracked-files=normal)"'
repo manifest -r -o "$REPO_ROOT/native-out/resolved-manifest.xml"
# envsetup intentionally reads unset variables; restore strict mode after setup.
set +u
source build/envsetup.sh
lunch "${LOCK[2]}"
set -u
export BUILD_DATETIME=1748736000
export BUILD_USERNAME=gw7-webview-ci
export BUILD_HOSTNAME=aosp-builder
m -j "$BUILD_JOBS" libwebviewchromium_loader libwebviewchromium_plat_support
PRODUCT_OUT=$(get_build_var PRODUCT_OUT)
for name in libwebviewchromium_loader libwebviewchromium_plat_support; do
  src="$PRODUCT_OUT/system/lib/$name.so"
  [[ -f "$src" ]] || { echo "Expected ARM32 output missing: $src" >&2; exit 1; }
  cp -- "$src" "$REPO_ROOT/native-out/$name.so"
done
# Use the compiler selected by this platform checkout for audit tooling too.
readelf_tool=$(find prebuilts/clang/host/linux-x86 -path '*/bin/llvm-readelf' -type f | sort | tail -n 1)
[[ -x "$readelf_tool" ]] || { echo 'Platform llvm-readelf missing' >&2; exit 1; }
python3 "$REPO_ROOT/tools/elf_audit.py" \
  --readelf "$AOSP_DIR/$readelf_tool" \
  --baseline "$REPO_ROOT/config/device-abi.json" \
  --native-dir "$REPO_ROOT/native-out" \
  --output "$REPO_ROOT/native-out/elf-audit.json"
python3 "$REPO_ROOT/tools/write_provenance.py" --aosp "$AOSP_DIR" --output "$REPO_ROOT/native-out/provenance.json"
mkdir -p "$REPO_ROOT/native-out/licenses"
cp frameworks/base/NOTICE "$REPO_ROOT/native-out/licenses/frameworks-base-NOTICE"
cp frameworks/base/native/webview/plat_support/LICENSE "$REPO_ROOT/native-out/licenses/plat-support-LICENSE"
echo 'Built and statically audited both ARM32 libraries. Device runtime testing is still required.'

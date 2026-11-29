#!/usr/bin/env bash
# Ordinary hosted runner; no repo/Soong or complete platform build.
set -euo pipefail
REPO_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
SRC_ROOT=${GW7_MINIMAL_SRC_DIR:-"${RUNNER_TEMP:-/tmp}/gw7-webview-minimal-src"}
[[ "$SRC_ROOT" = /* && "$SRC_ROOT" != / ]] || exit 2
python3 "$REPO_ROOT/tools/fetch_minimal_sources.py" --root "$SRC_ROOT" --ref 28.2.13676358
python3 "$REPO_ROOT/tools/build_native.py" --sources "$SRC_ROOT" --ndk "$ANDROID_NDK_HOME"
python3 "$REPO_ROOT/tools/build_preflight.py"

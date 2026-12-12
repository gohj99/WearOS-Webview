#!/system/bin/sh
# Preserve this firmware's library list, exposing only the WebView bridge.
# Basic mode uses demand loading; enhanced mode uses native-loader preloading.
src=$1
dst=$2
mode=${3:-basic}
case "$mode" in basic|enhanced) ;; *) exit 2 ;; esac
[ -r "$src" ] || { echo "Cannot read public library list: $src" >&2; exit 1; }
awk -v mode="$mode" '
  /^[[:space:]]*#/ || NF == 0 { print; next }
  $1 == "libwebviewchromium_plat_support.so" {
    if (!seen++) print "libwebviewchromium_plat_support.so" (mode == "enhanced" ? "" : " nopreload")
    next
  }
  { print }
  END { if (!seen) print "libwebviewchromium_plat_support.so" (mode == "enhanced" ? "" : " nopreload") }
' "$src" > "$dst"

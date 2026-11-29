#!/system/bin/sh
# Preserve this firmware's library list, exposing only the WebView bridge.
# nopreload keeps it discoverable without eager native-loader preloading.
src=$1
dst=$2
[ -r "$src" ] || { echo "Cannot read public library list: $src" >&2; exit 1; }
awk '
  /^[[:space:]]*#/ || NF == 0 { print; next }
  $1 == "libwebviewchromium_plat_support.so" {
    if (!seen++) print "libwebviewchromium_plat_support.so nopreload"
    next
  }
  { print }
  END { if (!seen) print "libwebviewchromium_plat_support.so nopreload" }
' "$src" > "$dst"

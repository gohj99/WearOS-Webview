#!/system/bin/sh
MODDIR=${0%/*}
case "$(getprop ro.zygote)" in
  zygote64*) WATCHDOG="$MODDIR/bin/link-probe-arm64-v8a" ;;
  *) WATCHDOG="$MODDIR/bin/link-probe-armeabi-v7a" ;;
esac
[ -x "$WATCHDOG" ] || { echo 'Missing process timeout helper' >&2; exit 1; }
# Both automatic and GWH-triggered retries use the same serialized operation.
LOCK="$MODDIR/.provider-install-lock"
mkdir "$LOCK" 2>/dev/null || { echo 'Provider installation already running'; exit 1; }
STAGE=
cleanup() {
  [ -z "$STAGE" ] || rm -f "$STAGE"
  rmdir "$LOCK"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
run_helper() {
  CLASSPATH="$MODDIR/preflight.jar" "$WATCHDOG" --run 30 /system/bin/app_process /system/bin \
    org.wearos.webview.ProviderRuntime "$@"
}
BASE="$MODDIR/system/app/WearOSWebview/WearOSWebview.apk"
if [ ! -f "$BASE" ]; then
  # Reinstall an existing OEM provider's own APK, never replace it with the
  # module's older/differently signed Chromium build.
  CURRENT=$(run_helper inspect) || { echo "$CURRENT"; exit 1; }
  BASE=$(printf '%s\n' "$CURRENT" | sed -n 's/^PROVIDER_PATH=//p')
  case "$BASE" in /system/*|/system_ext/*|/product/*|/data/app/*) ;;
    *) echo 'Existing provider is outside supported package paths; preserved' >&2; exit 1 ;;
  esac
  [ -f "$BASE" ] || { echo 'Existing provider APK is not accessible; preserved' >&2; exit 1; }
fi
PLAN=$(run_helper plan "$BASE") || { echo "$PLAN"; exit 1; }
echo "$PLAN"
ACTION=$(printf '%s\n' "$PLAN" | sed -n 's/^ACTION=//p')
case "$ACTION" in
  install)
    STAGE=$(mktemp /data/local/tmp/wearos-webview.XXXXXX.apk) || exit 1
    cp "$BASE" "$STAGE" && chmod 0644 "$STAGE" || exit 1
    /system/bin/restorecon "$STAGE" || exit 1
    # No downgrade flag: keep a newer same-signature provider.
    "$WATCHDOG" --run 90 /system/bin/pm install -r "$STAGE" || exit 1
    ;;
  ready) ;;
  *) echo 'Unknown provider action' >&2; exit 1 ;;
esac
run_helper verify "$BASE" > "$MODDIR/provider-runtime.txt.new" || {
  cat "$MODDIR/provider-runtime.txt.new"; exit 1;
}
mv -f "$MODDIR/provider-runtime.txt.new" "$MODDIR/provider-runtime.txt"
cat "$MODDIR/provider-runtime.txt"

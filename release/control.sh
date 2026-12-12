#!/system/bin/sh
# Protocol 1. Only prepares the next boot; never modifies a live mount namespace.
MODDIR=${0%/*}
read_mode() {
  mode=$(cat "$MODDIR/mode" 2>/dev/null)
  case "$mode" in basic|enhanced) ;; *) mode=basic ;; esac
}
prepare() {
  sh "$MODDIR/merge-public-libraries.sh" "$MODDIR/public.libraries.base.txt" \
    "$MODDIR/system/etc/public.libraries.txt.new" "$mode" || return 1
  chmod 0644 "$MODDIR/system/etc/public.libraries.txt.new" || return 1
  if [ -x /system/bin/chcon ]; then
    /system/bin/chcon u:object_r:system_file:s0 "$MODDIR/system/etc/public.libraries.txt.new" || return 1
  fi
  mv -f "$MODDIR/system/etc/public.libraries.txt.new" "$MODDIR/system/etc/public.libraries.txt"
}
case "$1" in
  basic|enhanced)
    mode=$1
    prepare || exit 1
    printf '%s\n' "$mode" > "$MODDIR/mode.new" || exit 1
    chmod 0600 "$MODDIR/mode.new" || exit 1
    mv -f "$MODDIR/mode.new" "$MODDIR/mode" || exit 1
    echo "REQUESTED_MODE=$mode"
    echo REBOOT_REQUIRED=1
    ;;
  prepare)
    read_mode
    prepare
    ;;
  status)
    read_mode
    echo PROTOCOL=1
    echo "REQUESTED_MODE=$mode"
    boot_id=$(cat /proc/sys/kernel/random/boot_id 2>/dev/null)
    recorded_id=$(cat "$MODDIR/boot-id" 2>/dev/null)
    if [ -n "$boot_id" ] && [ "$boot_id" = "$recorded_id" ]; then
      printf 'BOOT_MODE='; cat "$MODDIR/boot-mode"
    else
      echo BOOT_MODE=pending
    fi
    [ ! -f "$MODDIR/disable" ] || echo MODULE_DISABLED=1
    [ ! -f "$MODDIR/remove" ] || echo MODULE_REMOVING=1
    if [ "$MODDIR" = /data/adb/modules/wearos_webview ]; then
      case "$(getprop ro.zygote)" in
        zygote64*) watchdog="$MODDIR/bin/link-probe-arm64-v8a" ;;
        *) watchdog="$MODDIR/bin/link-probe-armeabi-v7a" ;;
      esac
      CLASSPATH="$MODDIR/preflight.jar" "$watchdog" --run 15 /system/bin/app_process /system/bin \
        org.wearos.webview.ProviderRuntime inspect
    fi
    ;;
  install-provider)
    [ "$MODDIR" = /data/adb/modules/wearos_webview ] || exit 2
    sh "$MODDIR/install-provider.sh"
    ;;
  *) echo 'Usage: control.sh basic|enhanced|prepare|status|install-provider' >&2; exit 2 ;;
esac

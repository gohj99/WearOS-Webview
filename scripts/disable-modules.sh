#!/system/bin/sh
# Run as root. Disable for the next manual boot; do not unmount live framework files.
echo WV_BEGIN
for d in /data/adb/modules/gw7_webview_restore /data/adb/modules_update/gw7_webview_restore /data/adb/modules/gw7_webview_probe /data/adb/modules_update/gw7_webview_probe; do
  if [ -d "$d" ]; then
    if touch "$d/disable" "$d/skip_mount"; then echo "DISABLED $d"; fi
  fi
done
echo NO_REBOOT_PERFORMED
echo WV_END

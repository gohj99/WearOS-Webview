#!/system/bin/sh
MODDIR=${0%/*}
echo WV_BEGIN
echo "CURRENT_BOOT_ID=$(cat /proc/sys/kernel/random/boot_id)"
for name in installer-info post-fs-data post-mount service; do
  echo "FILE=$name"
  if [ -f "$MODDIR/$name.txt" ]; then cat "$MODDIR/$name.txt"; else echo MISSING; fi
done
for p in $(pidof system_server); do
  echo "SYSTEM_SERVER_PID=$p"
  echo "SYSTEM_SERVER_NS=$(readlink /proc/$p/ns/mnt)"
  if [ -r "/proc/$p/root/system/etc/gw7_webview_probe.txt" ]; then
    echo "SYSTEM_SERVER_SENTINEL=$(cat /proc/$p/root/system/etc/gw7_webview_probe.txt)"
  else
    echo SYSTEM_SERVER_SENTINEL=missing_or_inaccessible
  fi
done
echo WV_END

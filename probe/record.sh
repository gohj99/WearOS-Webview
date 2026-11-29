#!/system/bin/sh
MODDIR=${0%/*}
stage=$1
case "$stage" in post-fs-data|post-mount|service) ;; *) exit 2 ;; esac
umask 077
out=$MODDIR/$stage.txt
{
  echo "STAGE=$stage"
  echo "BOOT_ID=$(cat /proc/sys/kernel/random/boot_id)"
  echo "UPTIME=$(cat /proc/uptime)"
  echo "BOOT_COMPLETED=$(getprop sys.boot_completed)"
  echo "ZYGOTE=$(getprop init.svc.zygote)"
  echo "ZYGOTE_SECONDARY=$(getprop init.svc.zygote_secondary)"
  echo "SYSTEM_SERVER_PID=$(pidof system_server)"
  if [ -r /system/etc/gw7_webview_probe.txt ]; then
    echo "SHELL_SENTINEL=$(cat /system/etc/gw7_webview_probe.txt)"
  else
    echo SHELL_SENTINEL=missing
  fi
  if [ -r /proc/1/root/system/etc/gw7_webview_probe.txt ]; then
    echo "INIT_SENTINEL=$(cat /proc/1/root/system/etc/gw7_webview_probe.txt)"
  else
    echo INIT_SENTINEL=missing_or_inaccessible
  fi
  echo "SHELL_NS=$(readlink /proc/self/ns/mnt)"
  echo "INIT_NS=$(readlink /proc/1/ns/mnt)"
} > "$out" 2>&1

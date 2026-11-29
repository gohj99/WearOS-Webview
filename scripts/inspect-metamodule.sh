#!/system/bin/sh
echo WV_BEGIN
echo METAMODULE_FILES
ls -l /data/adb/modules/magic_mount_rs
echo METAMOUNT_SCRIPT
if [ -f /data/adb/modules/magic_mount_rs/metamount.sh ]; then
  sed -n '1,130p' /data/adb/modules/magic_mount_rs/metamount.sh
fi
echo SYSTEM_SERVER_NAMESPACE
for p in $(pidof system_server); do
  readlink /proc/$p/ns/mnt
  awk '$5 == "/system/etc/permissions" {print}' /proc/$p/mountinfo
done
echo PATH_LIBS
for d in /system/lib /system_ext/lib /product/lib /vendor/lib /odm/lib /apex/com.android.art/lib /apex/com.android.runtime/lib /apex/com.android.webview/lib; do
  for n in libwebviewchromium_loader.so libwebviewchromium_plat_support.so; do
    [ ! -e "$d/$n" ] || ls -lZ "$d/$n"
  done
done
echo KERNEL_PAGESIZE
getconf PAGESIZE
echo WV_END

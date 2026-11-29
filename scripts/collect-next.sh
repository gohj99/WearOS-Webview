#!/system/bin/sh
# Read-only follow-up. Run only when requested; output stays bounded.
echo WV_BEGIN
echo FIRMWARE_HASHES
sha256sum /system/framework/services.jar /system/framework/framework.jar
echo PLATFORM_FILES
for n in libwebviewchromium_loader.so libwebviewchromium_plat_support.so libnativeloader.so libhwui.so; do
  for d in /system/lib /system_ext/lib /product/lib /apex/com.android.art/lib; do
    [ ! -f "$d/$n" ] || ls -lZ "$d/$n"
  done
done
echo CURRENT_NAMESPACES
readlink /proc/self/ns/mnt /proc/1/ns/mnt
echo MOUNT_SUMMARY
awk '$5 == "/system" || $5 == "/system/etc" || $5 == "/system/etc/permissions" || $5 ~ /\/data\/adb\/modules/ { print; n++; if (n == 8) exit }' /proc/1/mountinfo
echo WV_END

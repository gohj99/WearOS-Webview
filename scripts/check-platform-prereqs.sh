#!/system/bin/sh
echo WV_BEGIN
echo ADDITIONAL_SYSCONFIG
# Previously reported searches covered permission directories. Check the other
# feature input locations only; no recursive partition scan.
for d in /system/etc/sysconfig /system_ext/etc/sysconfig /product/etc/sysconfig /vendor/etc/sysconfig /odm/etc/sysconfig /oem/etc/permissions /oem/etc/sysconfig; do
  [ -d "$d" ] || continue
  for f in "$d"/*.xml; do
    [ -f "$f" ] || continue
    grep -nH 'android.software.webview' "$f"
  done
done
echo PLATFORM_DEPENDENCY_PATHS
for n in libdl.so liblog.so libnativeloader.so libandroidfw.so libcutils.so libhwui.so libnativehelper.so libui.so libutils.so libvulkan.so; do
  found=0
  for d in /system/lib /apex/com.android.art/lib /apex/com.android.runtime/lib /apex/com.android.runtime/lib/bionic; do
    if [ -f "$d/$n" ]; then echo "$d/$n"; found=1; fi
  done
  [ "$found" = 1 ] || echo "NOT_FOUND_IN_CHECKED_PATHS $n"
done
echo WV_END

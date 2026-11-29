#!/system/bin/sh
echo WV_BEGIN
echo WEBVIEW_LINKER_RULES
for f in /system/etc/public.libraries.txt /linkerconfig/ld.config.txt /system/etc/selinux/plat_service_contexts; do
  if [ -f "$f" ]; then grep -nH -i 'webview' "$f" | head -n 12; fi
done
echo WV_END

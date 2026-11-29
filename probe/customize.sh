#!/system/bin/sh
[ "$KSU" = true ] || abort "Install through the actual KernelSU manager."
[ "$BOOTMODE" = true ] || abort "Recovery installation is unsupported."
[ "$(getprop ro.product.model)" = SM-L315F ] || abort "Only SM-L315F is in scope."
[ "$(getprop ro.build.version.sdk)" = 36 ] || abort "Only SDK 36 is in scope."
set_perm_recursive "$MODPATH" 0 0 0755 0644
for name in customize.sh record.sh post-fs-data.sh post-mount.sh service.sh status.sh; do
  set_perm "$MODPATH/$name" 0 0 0755
done
ui_print "Mount probe only; no WebView feature/APK is enabled."
ui_print "KSU=$KSU_VER userspace=$KSU_VER_CODE kernel=$KSU_KERNEL_VER_CODE"
ui_print "Install-time version does not prove mount support. Review probe output after a manual reboot."
# Persist exactly the installer environment; never source the resulting text.
{
  echo "KSU_VER=$KSU_VER"
  echo "KSU_VER_CODE=$KSU_VER_CODE"
  echo "KSU_KERNEL_VER_CODE=$KSU_KERNEL_VER_CODE"
  echo "KSU_RUNTIME_MODE=${KSU_RUNTIME_MODE:-unknown}"
} > "$MODPATH/installer-info.txt"

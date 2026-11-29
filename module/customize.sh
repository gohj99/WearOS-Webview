#!/system/bin/sh
# Sourced by KernelSU's installer. Never execute this script directly.
[ "$KSU" = true ] || abort "Install through the actual KernelSU manager."
[ "$BOOTMODE" = true ] || abort "Recovery installation is unsupported."
[ "$(getprop ro.product.model)" = SM-L315F ] || abort "Only SM-L315F is in scope."
[ "$(getprop ro.build.version.sdk)" = 36 ] || abort "Only SDK 36 is in scope."
case ",$(getprop ro.product.cpu.abilist)," in
  *,armeabi-v7a,*) ;;
  *) abort "No armeabi-v7a ABI." ;;
esac
[ -z "$(getprop ro.product.cpu.abilist64)" ] || abort "This payload is for 32-bit Android only."
[ "${KSU_LATE_LOAD:-0}" != 1 ] || abort "Late-loaded KSU cannot meet the early mount requirement."
[ "${KSU_RUNTIME_MODE:-}" != late-load ] || abort "Early boot mounting is required."
set_perm_recursive "$MODPATH" 0 0 0755 0644
set_perm "$MODPATH/customize.sh" 0 0 0755
set_perm "$MODPATH/status.sh" 0 0 0755
# Do not remove this marker: this release is intentionally inert.
touch "$MODPATH/skip_mount"
ui_print "STAGED ONLY: system/ will NOT be mounted. No reboot is performed."
ui_print "KSU=$KSU_VER userspace=$KSU_VER_CODE kernel=$KSU_KERNEL_VER_CODE"
ui_print "Missing validation: KSU mount timing, platform libraries, recovery access."
ui_print "Use the separate gw7_webview_probe package to measure mounting first."

#!/system/bin/sh
# This installer is used only by the CI package containing both rebuilt .so files.
[ "$KSU" = true ] || abort "Install through KernelSU/ReSukiSU Manager."
[ "$BOOTMODE" = true ] || abort "Recovery ZIP installation is unsupported."
[ "${KSU_LATE_LOAD:-0}" != 1 ] || abort "Late-loaded KSU is unsupported."
[ "${KSU_RUNTIME_MODE:-}" != late-load ] || abort "Pre-zygote mounting is required."
[ "$(getprop ro.product.model)" = SM-L315F ] || abort "This release is for SM-L315F only."
[ "$(getprop ro.build.version.sdk)" = 36 ] || abort "This release is for SDK 36 only."
[ "$(getprop ro.zygote)" = zygote32 ] || abort "This release requires zygote32."
[ -z "$(getprop ro.product.cpu.abilist64)" ] || abort "ARM64 userspace is out of scope."
expected_fingerprint=$(cat "$MODPATH/firmware-fingerprint.txt")
[ "$(getprop ro.build.fingerprint)" = "$expected_fingerprint" ] || abort "Firmware fingerprint differs from the audited device."
[ "$(readlink /data/adb/metamodule)" = /data/adb/modules/magic_mount_rs ] || abort "Reviewed Magic Mount-rs metamodule not selected."
[ -f /data/adb/metamodule/module.prop ] || abort "Magic Mount-rs metadata missing."
[ ! -f /data/adb/metamodule/disable ] || abort "Magic Mount-rs is disabled."
[ ! -f /data/adb/metamodule/remove ] || abort "Magic Mount-rs is scheduled for removal."
grep -qx 'versionCode=402000' /data/adb/metamodule/module.prop || abort "This Magic Mount-rs version has not been reviewed."
ui_print "Checking firmware libraries and framework identity..."
sha256sum -c "$MODPATH/device-dependencies.sha256" > "$TMPDIR/gw7-device-abi.log" 2>&1 || {
  cat "$TMPDIR/gw7-device-abi.log"
  abort "Device dependencies differ. Rebuild and review the new firmware ABI first."
}
(
  cd "$MODPATH" || exit 1
  sha256sum -c payload.sha256
) > "$TMPDIR/gw7-payload-check.log" 2>&1 || {
  cat "$TMPDIR/gw7-payload-check.log"
  abort "Release payload checksum mismatch."
}
sh "$MODPATH/merge-public-libraries.sh" /system/etc/public.libraries.txt "$MODPATH/system/etc/public.libraries.txt" || abort "Cannot prepare the firmware's native library allowlist."
set_perm_recursive "$MODPATH" 0 0 0755 0644
set_perm "$MODPATH/customize.sh" 0 0 0755
set_perm "$MODPATH/verify.sh" 0 0 0755
set_perm "$MODPATH/merge-public-libraries.sh" 0 0 0755
set_perm "$MODPATH/system/lib/libwebviewchromium_loader.so" 0 0 0644 u:object_r:system_lib_file:s0
set_perm "$MODPATH/system/lib/libwebviewchromium_plat_support.so" 0 0 0644 u:object_r:system_lib_file:s0
ui_print "Experimental AOSP ARM32 bridges + WebView 134 development prebuilt."
ui_print "No system partition writes, SELinux allow rules, hooks or reboot."
ui_print "Static ABI checks passed in CI; successful rendering is not established."
ui_print "Disable module ID gw7_webview_restore to roll back on the next manual boot."

#!/system/bin/sh
# Invoked by KernelSU; no system writes, permissive policy or automatic reboot.
[ "$KSU" = true ] || abort "Install through KernelSU/ReSukiSU Manager."
[ "$BOOTMODE" = true ] || abort "Recovery ZIP installation is unsupported."
[ "${MODPATH##*/}" = wearos_webview ] || abort "Unexpected module directory."
[ "${KSU_LATE_LOAD:-0}" != 1 ] || abort "Early mounting is required; KSU late-load is unsupported."
[ "${KSU_RUNTIME_MODE:-}" != late-load ] || abort "Early mounting is required."
WV_SDK=$(getprop ro.build.version.sdk)
case "$WV_SDK" in
  36|37) ;;
  *) abort "Android 16 or 17 (SDK 36 or 37) is required. Detected SDK: ${WV_SDK:-unknown}." ;;
esac
case "$(getprop ro.zygote)" in
  zygote32) WV_ABIS=armeabi-v7a; WV_APK=arm; WV_PROCESS=/system/bin/app_process32 ;;
  zygote64) WV_ABIS=arm64-v8a; WV_APK=arm64; WV_PROCESS=/system/bin/app_process64 ;;
  zygote64_32|zygote32_64) WV_ABIS='armeabi-v7a arm64-v8a'; WV_APK=arm64; WV_PROCESS=/system/bin/app_process ;;
  *) abort "Unsupported zygote/architecture (ARM32 and ARM64 are included)." ;;
esac
case ",$(getprop ro.product.cpu.abilist)," in
  *,armeabi-v7a,*|*,arm64-v8a,*) ;;
  *) abort "This package supports ARM userspace only." ;;
esac
[ -x "$WV_PROCESS" ] || WV_PROCESS=/system/bin/app_process
[ -x "$WV_PROCESS" ] || abort "No usable app_process."

# Verify every immutable input BEFORE running the bundled checker/probes.
WV_LOG="$MODPATH/preflight.log"
if ! (cd "$MODPATH" && sha256sum -c payload.sha256) > "$TMPDIR/wear-webview-payload.log" 2>&1; then
  tail -n 12 "$TMPDIR/wear-webview-payload.log"
  abort "Release payload checksum mismatch."
fi
echo WV_PREFLIGHT_BEGIN > "$WV_LOG"
echo "SDK=$WV_SDK zygote=$(getprop ro.zygote) ABIs=$WV_ABIS" >> "$WV_LOG"
echo "Model=$(getprop ro.product.model) fingerprint=$(getprop ro.build.fingerprint)" >> "$WV_LOG"
WV_PREVIOUS_MODULE=/data/adb/modules/wearos_webview
WV_FORCE_PROVIDER=false
if [ -f "$WV_PREVIOUS_MODULE/system/app/WearOSWebview/WearOSWebview.apk" ]; then
  WV_FORCE_PROVIDER=true
fi
WV_CANDIDATE="$MODPATH/payload/webview-$WV_APK.apk"
WV_PROVIDER_STATE="$MODPATH/provider-state.txt"
# pm/cmd package passes installer FDs through a Binder ShellCommand transaction.
# Query PackageManager directly in the Java checker instead. Never interpret a
# failed transaction or a missing result as an absent provider.
rm -f "$WV_PROVIDER_STATE" || abort "Cannot clear previous provider preflight result."
case "$(getprop ro.zygote)" in
  zygote64*) WV_WATCHDOG="$MODPATH/payload/arm64-v8a/link-probe" ;;
  *) WV_WATCHDOG="$MODPATH/payload/armeabi-v7a/link-probe" ;;
esac
chmod 0755 "$WV_WATCHDOG" || abort "Cannot execute preflight helper."

# Inspect only the framework and system-server classpath JARs, no filesystem
# search. The Java checker caps both file count and decompressed DEX bytes.
WV_JARS='/system/framework/framework.jar:/system/framework/framework-minus-apex.jar:/system/framework/services.jar'
[ -z "$BOOTCLASSPATH" ] || WV_JARS="$WV_JARS:$BOOTCLASSPATH"
[ -z "$SYSTEMSERVERCLASSPATH" ] || WV_JARS="$WV_JARS:$SYSTEMSERVERCLASSPATH"
[ -z "$STANDALONE_SYSTEMSERVER_JARS" ] || WV_JARS="$WV_JARS:$STANDALONE_SYSTEMSERVER_JARS"
WV_ARGS=
WV_SEEN=:
WV_OLD_IFS=$IFS
IFS=:
for WV_JAR in $WV_JARS; do
  [ -f "$WV_JAR" ] || continue
  case "$WV_JAR" in /system/*|/system_ext/*|/product/*|/apex/*) ;; *) continue ;; esac
  case "$WV_JAR" in *[!a-zA-Z0-9_./@+-]*) abort "Unexpected characters in framework classpath." ;; esac
  case "$WV_SEEN" in *:"$WV_JAR":*) continue ;; esac
  WV_SEEN="$WV_SEEN$WV_JAR:"
  WV_ARGS="$WV_ARGS $WV_JAR"
done
IFS=$WV_OLD_IFS
# This is an isolated process: it does not initialize WebView or publish a
# system service. Read effective OEM resources instead of grepping APK strings.
if ! CLASSPATH="$MODPATH/preflight.jar" WEAR_WEBVIEW_APK="$WV_CANDIDATE" WEAR_WEBVIEW_ABIS="$WV_ABIS" WEAR_WEBVIEW_PROVIDER_STATE="$WV_PROVIDER_STATE" WEAR_WEBVIEW_FORCE_PROVIDER="$WV_FORCE_PROVIDER" "$WV_WATCHDOG" --run 60 "$WV_PROCESS" /system/bin org.wearos.webview.WearPreflight --device $WV_ARGS </dev/null >> "$WV_LOG" 2>&1; then
  tail -n 14 "$WV_LOG"
  abort "Framework/provider preflight failed. Read preflight.log above; no feature was mounted."
fi
WV_PROVIDER_ACTION=$(cat "$WV_PROVIDER_STATE" 2>> "$WV_LOG")
case "$WV_PROVIDER_ACTION" in
  supply) WV_SUPPLY_PROVIDER=true ;;
  reuse) WV_SUPPLY_PROVIDER=false ;;
  *) abort "No valid provider result from preflight; package state is unknown. See preflight.log." ;;
esac

if [ -e /data/adb/metamodule ]; then
  [ ! -f /data/adb/metamodule/disable ] || abort "Selected mounting metamodule is disabled."
  [ ! -f /data/adb/metamodule/remove ] || abort "Selected mounting metamodule is being removed."
  echo "Mount backend=$(readlink /data/adb/metamodule)" >> "$WV_LOG"
else
  ui_print "No metamodule selected: your KSU branch must provide built-in early system mounting."
  echo 'Mount backend=built-in/unconfirmed; validate timing after reboot' >> "$WV_LOG"
fi

# Retain native OEM bridges when present. Only absent system bridge files are
# supplied; matching SONAMEs alone do not qualify a device for installation.
mkdir -p "$MODPATH/system/lib" "$MODPATH/system/lib64" "$MODPATH/bin"
for WV_ABI in $WV_ABIS; do
  case "$WV_ABI" in
    armeabi-v7a) WV_LIB=lib ;;
    arm64-v8a) WV_LIB=lib64 ;;
  esac
  WV_PAYLOAD="$MODPATH/payload/$WV_ABI"
  [ -f "$WV_PAYLOAD/link-probe" ] || abort "Missing checker for $WV_ABI."
  chmod 0755 "$WV_PAYLOAD/link-probe"
  WV_LOADER=
  WV_SUPPORT=
  for WV_NAME in libwebviewchromium_loader.so libwebviewchromium_plat_support.so; do
    WV_FOUND=
    # Do not mistake files mounted by an older version of this module for OEM
    # files: the old mount disappears when this module is replaced next boot.
    if [ ! -f "$WV_PREVIOUS_MODULE/system/$WV_LIB/$WV_NAME" ]; then
      for WV_BASE in /system /system_ext /product; do
        if [ -f "$WV_BASE/$WV_LIB/$WV_NAME" ]; then WV_FOUND="$WV_BASE/$WV_LIB/$WV_NAME"; break; fi
      done
    fi
    # Only reuse libraries discoverable in standard system search paths. APEX
    # private paths are not assumed visible to the app's classloader namespace.
    if [ -z "$WV_FOUND" ]; then
      cp "$WV_PAYLOAD/$WV_NAME" "$MODPATH/system/$WV_LIB/$WV_NAME" || abort "Cannot stage bridge."
      WV_FOUND="$MODPATH/system/$WV_LIB/$WV_NAME"
      echo "SUPPLY $WV_ABI $WV_NAME" >> "$WV_LOG"
    else
      echo "REUSE $WV_ABI $WV_FOUND" >> "$WV_LOG"
    fi
    case "$WV_NAME" in *loader.so) WV_LOADER="$WV_FOUND" ;; *) WV_SUPPORT="$WV_FOUND" ;; esac
  done
  # ART's native-loader is an APEX library on modern Android. Its namespace is
  # different from an ordinary application; record the scope of this test.
  WV_LDPATH="/system/$WV_LIB:/system_ext/$WV_LIB:/product/$WV_LIB:/apex/com.android.art/$WV_LIB:/apex/com.android.runtime/$WV_LIB/bionic"
  if ! LD_LIBRARY_PATH="$WV_LDPATH" "$WV_PAYLOAD/link-probe" "$WV_LOADER" "$WV_SUPPORT" >> "$WV_LOG" 2>&1; then
    tail -n 16 "$WV_LOG"
    abort "Native $WV_ABI link test failed (missing symbol/library or namespace restriction)."
  fi
  cp "$WV_PAYLOAD/link-probe" "$MODPATH/bin/link-probe-$WV_ABI"
done

# Do not shadow an OEM or user-installed provider with an older test APK.
if [ "$WV_SUPPLY_PROVIDER" != true ]; then
  ui_print "Existing com.android.webview detected: retaining it (no APK replacement)."
  echo 'PROVIDER_REUSE com.android.webview (PackageManager API confirmed)' >> "$WV_LOG"
else
  mkdir -p "$MODPATH/system/app/WearOSWebview"
  cp "$MODPATH/payload/webview-$WV_APK.apk" "$MODPATH/system/app/WearOSWebview/WearOSWebview.apk" || abort "Cannot stage WebView APK."
  echo "PROVIDER_SUPPLY $WV_APK AOSP development prebuilt" >> "$WV_LOG"
fi
# Keep a source list so GWH can prepare enhanced mode in modules_update before
# the FIRST reboot. The boot hook repeats this before zygote starts.
cp /system/etc/public.libraries.txt "$MODPATH/public.libraries.base.txt" || abort "Cannot save native library allowlist."
WV_MODE=$(cat "$WV_PREVIOUS_MODULE/mode" 2>/dev/null)
case "$WV_MODE" in basic|enhanced) ;; *) WV_MODE=basic ;; esac
printf '%s\n' "$WV_MODE" > "$MODPATH/mode"
sh "$MODPATH/merge-public-libraries.sh" "$MODPATH/public.libraries.base.txt" "$MODPATH/system/etc/public.libraries.txt" "$WV_MODE" || abort "Cannot prepare native library allowlist."
set_perm_recursive "$MODPATH" 0 0 0755 0644
set_perm "$MODPATH/mode" 0 0 0600
for WV_SCRIPT in customize.sh verify.sh merge-public-libraries.sh control.sh post-fs-data.sh service.sh install-provider.sh; do set_perm "$MODPATH/$WV_SCRIPT" 0 0 0755; done
for WV_FILE in "$MODPATH"/bin/link-probe-*; do [ ! -f "$WV_FILE" ] || set_perm "$WV_FILE" 0 0 0755; done
for WV_FILE in "$MODPATH"/system/lib/*.so "$MODPATH"/system/lib64/*.so; do
  [ ! -f "$WV_FILE" ] || set_perm "$WV_FILE" 0 0 0644 u:object_r:system_lib_file:s0
done
echo 'WV_PREFLIGHT_END result=PASS' >> "$WV_LOG"
# Inputs were verified above; retain only selected executable/payload files.
rm -rf "$MODPATH/payload"
tail -n 14 "$WV_LOG"
ui_print "Checks passed for this device; successful rendering is still untested."
ui_print "Reboot manually, then run verify.sh and the WebView test app."
ui_print "After boot, the module installs its APK as a system-app update in /data/app."
ui_print "Mode=$WV_MODE. Standalone/basic use still requires disabling app module unmount."
ui_print "Rollback: disable module wearos_webview and reboot manually."

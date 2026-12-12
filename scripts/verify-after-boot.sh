#!/system/bin/sh
echo WV_BEGIN
echo MODULE_MODE
if [ -f "${0%/*}/control.sh" ]; then sh "${0%/*}/control.sh" status; fi
echo PROVIDER_INSTALL
tail -n 12 "${0%/*}/provider-install.log" 2>&1
echo INSTALL_PREFLIGHT
tail -n 14 "${0%/*}/preflight.log" 2>&1
echo ABI
getprop ro.zygote
getprop ro.product.cpu.abilist
echo FEATURE
pm has-feature android.software.webview
echo SERVICE
service check webviewupdate
echo PROVIDER_PATH
pm path com.android.webview
echo PROVIDER_STATE
dumpsys webviewupdate
echo PROVIDER_FLAGS
dumpsys package com.android.webview | grep -E 'codePath=|versionCode=|versionName=|primaryCpuAbi=|secondaryCpuAbi=|flags=|User [0-9]+:'
echo ZYGOTE_BRIDGE_MAPPINGS
for name in zygote zygote32 zygote64 webview_zygote; do
  for pid in $(pidof "$name"); do
    echo "PROCESS=$name PID=$pid"
    grep -E 'libwebviewchromium_(loader|plat_support)\.so' "/proc/$pid/maps" | head -n 8
  done
done
echo RELRO
for f in /data/misc/shared_relro/libwebviewchromium32.relro /data/misc/shared_relro/libwebviewchromium64.relro; do
  if [ -e "$f" ]; then ls -lZ "$f"; else echo "ABSENT $f (not itself proof of failure)"; fi
done
echo WV_END

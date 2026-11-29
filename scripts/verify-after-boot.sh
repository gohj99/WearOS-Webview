#!/system/bin/sh
echo WV_BEGIN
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
echo RELRO
for f in /data/misc/shared_relro/libwebviewchromium32.relro; do
  if [ -e "$f" ]; then ls -lZ "$f"; else echo "ABSENT $f (not itself proof of failure)"; fi
done
echo WV_END

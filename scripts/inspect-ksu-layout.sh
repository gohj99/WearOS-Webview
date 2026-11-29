#!/system/bin/sh
echo WV_BEGIN
echo MODULE_LIST
/data/adb/ksud module list
echo MODULE_DIR
ls -la /data/adb/modules
echo METAMODULE
readlink /data/adb/metamodule
ls -ld /data/adb/modules/magic_mount_rs
cat /data/adb/modules/magic_mount_rs/module.prop
echo MANAGER_VERSION
dumpsys package com.resukisu.resukisu | grep -E 'versionCode=|versionName='
echo MOUNTS
awk '$0 ~ /KSU|magic_mount|\/data\/adb/ { print; n++; if (n == 14) exit }' /proc/1/mountinfo
echo WV_END

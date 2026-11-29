#!/system/bin/sh
echo WV_BEGIN
MODDIR=${0%/*}
if [ -f "$MODDIR/skip_mount" ]; then echo STAGED_MOUNT_DISABLED; else echo MOUNT_MARKER_ABSENT_NOT_A_COMPATIBILITY_RESULT; fi
service check webviewupdate
echo WV_END

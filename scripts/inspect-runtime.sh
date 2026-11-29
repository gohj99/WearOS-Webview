#!/system/bin/sh
echo WV_BEGIN
echo KERNEL_INTERFACE
/data/adb/ksud kernel --help
echo ACCESS
getprop sys.boot_completed
getprop persist.adb.tls_server.enable
echo METAMODULE_CONFIG
cat /data/adb/modules/magic_mount_rs/config.toml
echo MODULE_LOG_FILES
ls -l /data/adb/ksu/log
echo WV_END

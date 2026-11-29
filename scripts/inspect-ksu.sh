#!/system/bin/sh
echo WV_BEGIN
echo KSUD_HELP
/data/adb/ksud --help
echo KSUD_MODULE_HELP
/data/adb/ksud module --help
echo KSUD_IDENTITY
sha256sum /data/adb/ksud
echo KSU_DIR
ls -ld /data/adb/modules /data/adb/metamodule /data/adb/ksu /data/adb/ksu/bin
echo MANAGER_PACKAGE
pm list packages | grep -iE 'kernelsu|bakasu|sukisu'
echo WV_END

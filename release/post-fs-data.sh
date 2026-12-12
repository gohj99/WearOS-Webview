#!/system/bin/sh
MODDIR=${0%/*}
# No installation from the previous boot can still own this lock.
rmdir "$MODDIR/.provider-install-lock" 2>/dev/null
rm -f "$MODDIR/provider-runtime.txt" "$MODDIR/provider-runtime.txt.new"
# Runs before metamodule mounting and zygote startup. Never call PackageManager here.
if sh "$MODDIR/control.sh" prepare; then
  mode=$(cat "$MODDIR/mode" 2>/dev/null)
  case "$mode" in basic|enhanced) ;; *) mode=basic ;; esac
  printf '%s\n' "$mode" > "$MODDIR/boot-mode"
  chmod 0600 "$MODDIR/boot-mode"
  cat /proc/sys/kernel/random/boot_id > "$MODDIR/boot-id" || rm -f "$MODDIR/boot-mode"
  [ ! -f "$MODDIR/boot-id" ] || chmod 0600 "$MODDIR/boot-id"
else
  echo 'WebView: could not prepare public library configuration' >&2
  # Keep a failed preparation from being reported as an active enhanced boot.
  rm -f "$MODDIR/boot-mode" "$MODDIR/boot-id"
fi

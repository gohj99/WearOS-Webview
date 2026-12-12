#!/system/bin/sh
MODDIR=${0%/*}
# Package installation is deliberately deferred until Android is running.
attempt=0
while [ "$(getprop sys.boot_completed)" != 1 ]; do
  attempt=$((attempt + 1))
  [ "$attempt" -lt 120 ] || exit 1
  sleep 2
done
sh "$MODDIR/install-provider.sh" > "$MODDIR/provider-install.log" 2>&1

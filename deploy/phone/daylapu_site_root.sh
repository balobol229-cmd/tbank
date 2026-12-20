#!/system/bin/sh
# Starts DayLapu.Api inside the Debian rootfs on the phone. Must run as root.
ROOTFS=/data/local/affine/mnt
APP=/opt/daylapu

if ! mountpoint -q "$ROOTFS/proc"; then
    mount -t proc proc "$ROOTFS/proc"
fi

exec chroot "$ROOTFS" "$APP/start.sh"

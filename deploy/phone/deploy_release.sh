#!/system/bin/sh
# Atomic DayLapu release deploy on the phone. Must run as root.
# Usage: sh deploy_release.sh /data/data/com.termux/files/home/.daylapu/incoming.tar.gz
ARCHIVE="${1:?usage: deploy_release.sh <archive.tar.gz>}"
ROOTFS=/data/local/affine/mnt
APP="$ROOTFS/opt/daylapu"
STAGE="$ROOTFS/opt/daylapu.release"
BACKUP="$ROOTFS/opt/daylapu.old"
FAILED="$ROOTFS/opt/daylapu.failed"
LOCK=/data/data/com.termux/files/home/.daylapu/deploy.lock
LOG="$ROOTFS/opt/daylapu.deploy.log"
export PATH=/system/bin:/system/xbin:/sbin:/data/data/com.termux/files/usr/bin

log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> "$LOG"; }

stop_app() {
    pkill -f "DayLapu.Api --contentRoot /opt/daylapu" 2>/dev/null || true
    sleep 2
    pkill -9 -f "DayLapu.Api --contentRoot /opt/daylapu" 2>/dev/null || true
}

start_app() {
    ( chroot "$ROOTFS" /opt/daylapu/start.sh >> "$ROOTFS/opt/daylapu.daylapu.log" 2>&1 & )
}

wait_healthy() {
    i=0
    while [ "$i" -lt 40 ]; do
        sleep 1
        code=$(curl -s -m 2 -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/api/health 2>/dev/null || true)
        if [ "$code" = "200" ]; then
            return 0
        fi
        i=$((i + 1))
    done
    return 1
}

[ -f "$ARCHIVE" ] || { log "FAILED: archive $ARCHIVE not found"; exit 1; }
touch "$LOCK"
trap 'rm -f "$LOCK"' EXIT

log "deploy started: $ARCHIVE"
rm -rf "$STAGE" "$FAILED"
mkdir -p "$STAGE"
if ! tar -xzf "$ARCHIVE" -C "$STAGE"; then
    log "FAILED: cannot extract archive"
    exit 1
fi
if [ ! -x "$STAGE/bin/DayLapu.Api" ] || [ ! -f "$STAGE/start.sh" ]; then
    log "FAILED: incomplete release (no bin/DayLapu.Api or start.sh)"
    exit 1
fi
chmod +x "$STAGE/start.sh" "$STAGE/bin/DayLapu.Api"

# Stop the old process before copying the SQLite database so the copy is consistent.
stop_app

# Preserve runtime data (donations, pets, chats) and local .env across deploys.
mkdir -p "$STAGE/data"
for f in daylapu.db daylapu.db-shm daylapu.db-wal; do
    if [ -f "$APP/data/$f" ]; then
        cp -a "$APP/data/$f" "$STAGE/data/$f"
    fi
done
if [ -f "$APP/.env" ] && [ ! -f "$STAGE/.env" ]; then
    cp -a "$APP/.env" "$STAGE/.env"
fi

rm -rf "$BACKUP"
mv "$APP" "$BACKUP"
mv "$STAGE" "$APP"
start_app

if wait_healthy; then
    log "deploy OK: $(grep -m1 '^#' /data/data/com.termux/files/home/.daylapu/links.txt 2>/dev/null)"
    rm -f "$ARCHIVE"
    exit 0
fi

# Roll back to the previous working release.
log "health check failed, rolling back"
stop_app
mv "$APP" "$FAILED"
mv "$BACKUP" "$APP"
start_app
if wait_healthy; then
    log "rollback OK"
else
    log "rollback ALSO unhealthy"
fi
exit 1

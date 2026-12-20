#!/bin/bash
# Forced command for the "daylapu-deploy" user on the VPS.
# Reads a release tar.gz from stdin and pushes it to the phone over the Nebula mesh
# (fallback: local reverse-SSH relay) where deploy_release.sh swaps the app atomically.
set -euo pipefail
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
KEY=/home/daylapu-deploy/.ssh/id_ed25519
PHONE_USER=u0_a161
PHONE_HOME=/data/data/com.termux/files/home/.daylapu

WORK=$(mktemp -d /tmp/daylapu-ci.XXXXXX)
trap 'rm -rf "$WORK"' EXIT
ARCHIVE="$WORK/daylapu_release.tar.gz"

cat > "$ARCHIVE"
if ! tar -tzf "$ARCHIVE" >/dev/null 2>&1; then
    echo "invalid release archive" >&2
    exit 1
fi
tar -xzf "$ARCHIVE" -C "$WORK" ./deploy_release.sh

phone_ssh() {
    ssh -i "$KEY" -o BatchMode=yes -o ConnectTimeout=8 -o StrictHostKeyChecking=accept-new "$@"
}
phone_scp() {
    scp -q -i "$KEY" -o BatchMode=yes -o ConnectTimeout=8 -o StrictHostKeyChecking=accept-new "$@"
}

PHONE_HOST=""
PHONE_PORT=""
for candidate in "10.147.20.13 8022" "127.0.0.1 18022"; do
    set -- $candidate
    if phone_ssh -p "$2" "$PHONE_USER@$1" "true" </dev/null 2>/dev/null; then
        PHONE_HOST="$1"
        PHONE_PORT="$2"
        break
    fi
done
if [ -z "$PHONE_HOST" ]; then
    echo "phone is unreachable from VPS" >&2
    exit 1
fi

phone_scp -P "$PHONE_PORT" "$WORK/deploy_release.sh" "$PHONE_USER@$PHONE_HOST:$PHONE_HOME/deploy_release.sh"
phone_scp -P "$PHONE_PORT" "$ARCHIVE" "$PHONE_USER@$PHONE_HOST:$PHONE_HOME/incoming.tar.gz"
phone_ssh -p "$PHONE_PORT" "$PHONE_USER@$PHONE_HOST" \
    "chmod 700 $PHONE_HOME/deploy_release.sh && su -c \"sh $PHONE_HOME/deploy_release.sh $PHONE_HOME/incoming.tar.gz\""

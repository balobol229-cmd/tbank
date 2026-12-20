#!/data/data/com.termux/files/usr/bin/bash
# DayLapu hosting supervisor (runs as Termux user on the phone).
# - keeps DayLapu.Api alive in the Debian chroot (port 8000)
# - renews the UPnP port forward on the router (direct HTTP access)
# - writes the currently valid public links to ~/.daylapu/links.txt
#   (HTTPS is terminated by Caddy on the VPS at https://45.91.248.78:9443)

export HOME=/data/data/com.termux/files/home
export PREFIX=/data/data/com.termux/files/usr
export PATH="$PREFIX/bin:/system/bin:/system/xbin"
export LD_LIBRARY_PATH="$PREFIX/lib"

DIR="$HOME/.daylapu"
mkdir -p "$DIR"

log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> "$DIR/supervisor.log"; }

ensure_site() {
    # A deployment is swapping the app directory; do not race with it.
    if [ -f "$DIR/deploy.lock" ]; then
        return
    fi
    # Android hidepid hides root processes from the Termux user, so probe the port.
    if ! curl -fsS -m 5 http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
        log "starting DayLapu.Api"
        nohup su -c "sh $DIR/daylapu_site_root.sh" >> "$DIR/site.log" 2>&1 < /dev/null &
    fi
}

renew_upnp() {
    python3 "$DIR/daylapu_expose.py" open 8000 8000 >> "$DIR/upnp.log" 2>&1
    tail -n 1 "$DIR/upnp.log" | sed -n 's/^opened http:\/\///p' > "$DIR/public-endpoint.txt"
}

links_loop() {
    while true; do
        http_url="http://$(cat "$DIR/public-endpoint.txt" 2>/dev/null)"
        {
            echo "# updated: $(date '+%Y-%m-%d %H:%M:%S')"
            echo "primary_https: https://daylapu.45.91.248.78.sslip.io:9443"
            echo "ip_https: https://45.91.248.78:9443"
            [ "$http_url" != "http://" ] && echo "direct_http: $http_url"
        } > "$DIR/links.txt.tmp" && mv "$DIR/links.txt.tmp" "$DIR/links.txt"
        sleep 5
    done
}

lock_file="$DIR/supervisor.pid"
if [ -f "$lock_file" ] && kill -0 "$(cat "$lock_file")" 2>/dev/null; then
    exit 0
fi
echo $$ > "$lock_file"
log "supervisor started (pid $$)"

ensure_site

( while true; do renew_upnp; sleep 1500; done ) &
( links_loop ) &

# Watchdog: keep the site process alive.
while true; do
    ensure_site
    sleep 20
done

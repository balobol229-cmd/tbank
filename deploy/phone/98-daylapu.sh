#!/system/bin/sh
# Magisk service.d hook: autostart the DayLapu site and its HTTPS tunnels on boot.
TERMUX_HOME=/data/data/com.termux/files/home
PREFIX=/data/data/com.termux/files/usr
DIR="$TERMUX_HOME/.daylapu"

TRIES=0
while [ ! -x "$PREFIX/bin/python3" ] && [ "$TRIES" -lt 30 ]; do
    sleep 2
    TRIES=$((TRIES + 1))
done

TRIES=0
while [ -z "$(ip -4 addr show wlan0 2>/dev/null | grep 'inet ')" ] && [ "$TRIES" -lt 30 ]; do
    sleep 2
    TRIES=$((TRIES + 1))
done

if [ -f "$DIR/supervisor.sh" ]; then
    su 10161 -c "export HOME=$TERMUX_HOME; export PREFIX=$PREFIX; export PATH=$PREFIX/bin:/system/bin:/system/xbin; export LD_LIBRARY_PATH=$PREFIX/lib; cd $TERMUX_HOME; nohup $PREFIX/bin/bash $DIR/supervisor.sh > $DIR/boot.log 2>&1 < /dev/null &"
fi

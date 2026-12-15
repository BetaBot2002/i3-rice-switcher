#!/usr/bin/env bash
# Launch Polybar across all connected X11 monitors (primary gets the system tray)

CONFIG="$HOME/.config/polybar/floating_bar/config.ini"

pkill -x polybar 2>/dev/null || true
while pgrep -u "$UID" -x polybar >/dev/null; do
    sleep 0.2
done

if ! command -v xrandr >/dev/null 2>&1; then
    polybar --config="$CONFIG" primary >/tmp/polybar.log 2>&1 &
    exit 0
fi

PRIMARY="$(xrandr --query | awk '/ connected primary/ {print $1; exit}')"
CONNECTED="$(xrandr --query | awk '/ connected/ {print $1}')"

if [ -z "$PRIMARY" ]; then
    PRIMARY="$(printf "%s\n" "$CONNECTED" | head -n 1)"
fi

for m in $CONNECTED; do
    if [ "$m" = "$PRIMARY" ]; then
        MONITOR="$m" polybar --reload --config="$CONFIG" primary >/tmp/polybar-"$m".log 2>&1 &
    else
        MONITOR="$m" polybar --reload --config="$CONFIG" example >/tmp/polybar-"$m".log 2>&1 &
    fi
done

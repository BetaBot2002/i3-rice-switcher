#!/usr/bin/env bash
# Start Picom with GLX (dual_kawase blur), falling back to xrender if GLX fails

pkill -x picom 2>/dev/null || true
while pgrep -u "$UID" -x picom >/dev/null; do
    sleep 0.1
done

if ! picom --config "$HOME/.config/picom/picom.conf" -b; then
    picom --config "$HOME/.config/picom/picom.conf" --backend xrender --blur-method none -b
fi

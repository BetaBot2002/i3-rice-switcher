#!/usr/bin/env bash
# Auto-configure single or dual monitors on X11 (preferring 1920x1080), set DPI, wallpaper, and Polybar

if [ -f "$HOME/.config/i3/current-wallpaper" ]; then
    WALLPAPER="$HOME/.config/i3/current-wallpaper"
else
    WALLPAPER="$HOME/Pictures/Wallpapers/ocean-blue-dark.jpg"
fi

if [ -x "$HOME/.screenlayout/default.sh" ]; then
    "$HOME/.screenlayout/default.sh"
elif command -v xrandr >/dev/null 2>&1; then
    XRANDR_OUT="$(xrandr --query)"
    mapfile -t CONNECTED < <(printf "%s\n" "$XRANDR_OUT" | awk '/ connected/ {print $1}')
    mapfile -t DISCONNECTED < <(printf "%s\n" "$XRANDR_OUT" | awk '/ disconnected/ {print $1}')

    CMD=(xrandr)
    PREV=""
    for out in "${CONNECTED[@]}"; do
        HAS_1080=$(printf "%s\n" "$XRANDR_OUT" | awk -v out="$out" '
            $1 == out && $2 == "connected" { in_out=1; next }
            in_out && /^[^ ]/ { in_out=0 }
            in_out && $1 == "1920x1080" { found=1; exit }
            END { exit !found }
        ' && echo yes || echo no)

        if [ "$HAS_1080" = "yes" ]; then
            MODE_ARGS=(--mode 1920x1080)
        else
            MODE_ARGS=(--auto)
        fi

        if [ -z "$PREV" ]; then
            CMD+=(--output "$out" --primary "${MODE_ARGS[@]}")
        else
            CMD+=(--output "$out" "${MODE_ARGS[@]}" --right-of "$PREV")
        fi
        PREV="$out"
    done

    for out in "${DISCONNECTED[@]}"; do
        CMD+=(--output "$out" --off)
    done

    if [ "${#CONNECTED[@]}" -gt 0 ]; then
        "${CMD[@]}"
        xrandr --dpi 144
    fi
fi

if [ -f "$WALLPAPER" ] && command -v feh >/dev/null 2>&1; then
    feh --no-fehbg --bg-fill "$WALLPAPER"
fi

if [ -x "$HOME/.config/polybar/launch.sh" ]; then
    "$HOME/.config/polybar/launch.sh"
fi

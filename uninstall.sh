#!/usr/bin/env bash
set -euo pipefail

APP_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/i3-rice-switcher"
BIN_FILE="$HOME/.local/bin/i3-rice-switcher"
DESKTOP_FILE="${XDG_DATA_HOME:-$HOME/.local/share}/applications/i3-rice-switcher.desktop"
ICON_FILE="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps/i3-rice-switcher.svg"
RICES_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/i3-rices"

PURGE_RICES=0
if [[ "${1:-}" == "--purge-rices" ]]; then
    PURGE_RICES=1
fi

rm -rf "$APP_HOME" "$BIN_FILE" "$DESKTOP_FILE" "$ICON_FILE"
echo "Removed i3-rice-switcher binary, package files, desktop entry, and icon."

if [[ "$PURGE_RICES" -eq 1 ]]; then
    rm -rf "$RICES_DIR"
    echo "Removed $RICES_DIR."
else
    echo "Kept your rice bundles in $RICES_DIR (pass --purge-rices to remove them too)."
fi

#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/i3-rice-switcher"
BIN_DIR="$HOME/.local/bin"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
RICES_DIR="$CONFIG_DIR/i3-rices"

INSTALL_RICES=1
FORCE_RICES=0
SETUP_I3=0
LINK_DEV=0

usage() {
    cat <<'EOF'
Usage: ./install.sh [OPTIONS]

Install i3-rice-switcher for the current user without requiring root or pip.

Options:
  --dev              Symlink src/i3_rice_switcher instead of copying (for contributors)
  --with-i3-config   Back up ~/.config/i3/config and install modular config + core.conf + scripts
  --force-rices      Overwrite existing starter rices in ~/.config/i3-rices
  --no-rices         Do not copy starter rices into ~/.config/i3-rices
  -h, --help         Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --dev) LINK_DEV=1 ;;
        --with-i3-config) SETUP_I3=1 ;;
        --force-rices) FORCE_RICES=1 ;;
        --no-rices) INSTALL_RICES=0 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown option: $1" >&2; usage; exit 1 ;;
    esac
    shift
done

echo "==> Checking Python & PyGObject..."
python3 - <<'PY' || { echo "Missing Python 3.11+ or GTK3 PyGObject (install 'python' and 'python-gobject' + 'gtk3')." >&2; exit 1; }
import sys
if sys.version_info < (3, 11):
    raise SystemExit("Python 3.11+ is required")
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, GdkPixbuf  # noqa: F401
PY

mkdir -p "$APP_HOME" "$BIN_DIR" "$APPS_DIR" "$ICONS_DIR" "$RICES_DIR"

rm -rf "$APP_HOME/i3_rice_switcher"
if [[ "$LINK_DEV" -eq 1 ]]; then
    ln -s "$ROOT_DIR/src/i3_rice_switcher" "$APP_HOME/i3_rice_switcher"
else
    cp -a "$ROOT_DIR/src/i3_rice_switcher" "$APP_HOME/i3_rice_switcher"
fi

cat > "$BIN_DIR/i3-rice-switcher" <<EOF
#!/usr/bin/env bash
export PYTHONPATH="$APP_HOME\${PYTHONPATH:+:\$PYTHONPATH}"
exec python3 -m i3_rice_switcher "\$@"
EOF
chmod +x "$BIN_DIR/i3-rice-switcher"

cp "$ROOT_DIR/data/i3-rice-switcher.svg" "$ICONS_DIR/i3-rice-switcher.svg"
sed -e "s|^Exec=.*|Exec=$BIN_DIR/i3-rice-switcher|" \
    -e "s|^TryExec=.*|TryExec=$BIN_DIR/i3-rice-switcher|" \
    "$ROOT_DIR/data/i3-rice-switcher.desktop" > "$APPS_DIR/i3-rice-switcher.desktop"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor" >/dev/null 2>&1 || true
fi

if [[ "$INSTALL_RICES" -eq 1 ]]; then
    echo "==> Installing starter rices into $RICES_DIR..."
    for rice in "$ROOT_DIR"/rices/*/; do
        id="$(basename "$rice")"
        target="$RICES_DIR/$id"
        if [[ -d "$target" && "$FORCE_RICES" -eq 0 ]]; then
            echo "    [skip] $id already exists (pass --force-rices to overwrite)"
        else
            rm -rf "$target"
            cp -a "$rice" "$target"
            find "$target" -name '*.sh' -exec chmod +x {} +
            echo "    [ok]   $id"
        fi
    done
fi

if [[ "$SETUP_I3" -eq 1 ]]; then
    I3_DIR="$CONFIG_DIR/i3"
    mkdir -p "$I3_DIR/scripts"
    if [[ -f "$I3_DIR/config" ]]; then
        bak="$I3_DIR/config.bak.$(date +%Y%m%d-%H%M%S)"
        cp "$I3_DIR/config" "$bak"
        echo "==> Backed up existing i3 config to $bak"
    fi
    cp "$ROOT_DIR/examples/i3/config" "$I3_DIR/config"
    cp "$ROOT_DIR/examples/i3/core.conf" "$I3_DIR/core.conf"
    touch "$I3_DIR/theme-post.conf"
    cp "$ROOT_DIR/examples/i3/scripts/"* "$I3_DIR/scripts/"
    chmod +x "$I3_DIR/scripts/"*.sh

    if [[ ! -f "$I3_DIR/theme.conf" && -d "$RICES_DIR/ocean-blue" ]]; then
        echo "==> Applying default ocean-blue theme without restarting..."
        "$BIN_DIR/i3-rice-switcher" apply ocean-blue --no-reload
    fi
fi

echo
echo "Installation complete!"
echo "  Binary:   $BIN_DIR/i3-rice-switcher"
echo "  Rices:    $RICES_DIR"
if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
    echo "  Note:     Add '$BIN_DIR' to PATH (e.g. export PATH=\"\$HOME/.local/bin:\$PATH\")."
fi
echo
echo "Run '$BIN_DIR/i3-rice-switcher' to open the visual switcher, or see docs/INSTALL.md."

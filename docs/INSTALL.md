# Installation & Usage Guide

This guide covers everything needed to install **i3 Rice Switcher** on Arch Linux (or Arch-based distributions like EndeavourOS / CachyOS), split your existing `i3` config cleanly, and configure GUI privilege elevation for one-click package installation.

---

## 1. Prerequisites

### Required System Packages
Install Python, GTK3 bindings, and the core i3 desktop stack:

```bash
sudo pacman -S --needed \
  python python-gobject gtk3 \
  i3-wm polybar rofi picom dunst feh alacritty \
  xorg-xrandr polkit-gnome libnotify
```

### Optional Packages
- **Clipboard & Screenshots (used in `examples/i3/core.conf`):** `clipmenu`, `maim`, `xclip`, `arandr`, `nemo`, `kitty`
- **AUR Package Support (for themes declaring `[packages].aur`):** `yay` or `paru`
- **Nerd Font Icons (for Polybar & Rofi glyphs):** A Nerd Font such as `ttf-maplemono-nf-unhinted` or `CodeNewRoman` Nerd Font

---

## 2. Installing i3 Rice Switcher

Clone the repository and run the installer:

```bash
git clone https://github.com/<your-username>/i3-rice-switcher.git
cd i3-rice-switcher
./install.sh
```

### Installer Flags
| Flag | Effect |
| --- | --- |
| *(none)* | Installs the Python package to `~/.local/share/i3-rice-switcher`, creates `~/.local/bin/i3-rice-switcher`, registers `.desktop` + SVG icon, and copies starter rices into `~/.config/i3-rices` (skipping existing ones). |
| `--with-i3-config` | Backs up your existing `~/.config/i3/config` with a timestamp, installs modular `config` + `core.conf` + `scripts/`, and applies `ocean-blue` as the starter `theme.conf`. |
| `--dev` | Symlinks `src/i3_rice_switcher` instead of copying so local edits take effect immediately. |
| `--force-rices` | Overwrites starter rice folders in `~/.config/i3-rices` with the copies from `rices/`. |
| `--no-rices` | Installs the switcher without copying the bundled themes. |

Ensure `~/.local/bin` is on your `PATH`:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

---

## 3. Integrating With an Existing i3 Config

If you ran `./install.sh` **without** `--with-i3-config` because you want to keep your own i3 keybindings, split your setup manually in two minutes:

1. Move your hardware, startup, workspace, and keybinding rules into `~/.config/i3/core.conf`.
2. Let `~/.config/i3/config` simply include the active theme first and your core config second:

```ini
include ~/.config/i3/theme.conf
include ~/.config/i3/core.conf
```

3. Add switcher bindings to `~/.config/i3/core.conf`:

```ini
# Launchers
bindsym $mod+t exec --no-startup-id ~/.local/bin/i3-rice-switcher --rofi
bindsym $mod+Shift+t exec --no-startup-id ~/.local/bin/i3-rice-switcher

# Let themes define $rice_term and $rice_lock
bindsym $mod+Return exec --no-startup-id $rice_term
```

*(The GTK3 UI opens as a normal tiled i3 window by default. If you prefer floating mode, add `for_window [class="I3-rice-switcher"] floating enable, move position center`.)*

4. Ensure your autostart runs compositor & wallpaper/Polybar reloads on `exec_always`:

```ini
exec --no-startup-id /usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1
exec --no-startup-id dunst
exec_always --no-startup-id ~/.config/picom/launch.sh
exec_always --no-startup-id ~/.config/i3/scripts/monitors.sh
```

> [!IMPORTANT]
> Make sure a Polkit agent (`/usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1`) is running in your session so `pkexec pacman -S ...` can show a graphical password prompt when installing missing theme packages from the UI.

5. Reload i3 (`Mod+Shift+r` or `i3-msg restart`).

---

## 4. Daily Usage

### Visual Switcher (`Super + Shift + t` or App Launcher)
- Browse all themes on the left sidebar; filter by **All**, **Ready**, or **Missing Pkgs**, or press **`Ctrl + F`** to search by name, style, or package.
- Click any **Color Palette swatch** to copy its hex value (`#RRGGBB`) to your clipboard.
- Click **Validate** to verify `i3`, `polybar`, `rofi`, and shell syntax before applying.
- Click **Apply Rice** (or **Install N Pkg & Apply** if dependencies are missing). An automatic backup of your previous configs is taken before switching—if validation fails, your previous setup is restored automatically.
- Click **+ Snapshot Current** in the top bar anytime to package your currently active desktop configs into a brand new rice bundle.

### Rofi Quick-Picker (`Super + t`)
- Launches a compact searchable Rofi menu with scaled rice preview thumbnails.
- Press `Enter` on any entry to install missing packages (if any) and switch immediately.

### Polybar Widget
Each bundled Polybar config includes `[module/theme]` (``) on the right bar:
- **Left-click:** Opens the GTK3 Rice Switcher
- **Right-click:** Opens the Rofi Quick-Picker

### Command Line
```bash
i3-rice-switcher list                    # List rices and missing packages
i3-rice-switcher info catppuccin-mocha   # Inspect manifest metadata
i3-rice-switcher apply tokyo-night       # Install missing deps + apply + reload i3
i3-rice-switcher apply ocean-blue --no-reload
i3-rice-switcher validate                # Validate every bundle in ~/.config/i3-rices
```

---

## 5. Environment Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `I3_RICES_DIR` | `~/.config/i3-rices` | Override the directory scanned for rice bundles |
| `XDG_CONFIG_HOME` | `~/.config` | Target root where `i3/`, `polybar/`, `rofi/`, etc. live |
| `XDG_CACHE_HOME` | `~/.cache` | Stores `i3-rice-switcher/backup-last` rollback backups |

---

## 6. Uninstalling & Troubleshooting

To remove the switcher while preserving your `~/.config/i3-rices` themes:

```bash
./uninstall.sh
```

Pass `--purge-rices` to remove `~/.config/i3-rices` as well.

### Common Issues
- **`pkexec` fails with "No authentication agent found":** Start `/usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1 &` or run `i3-rice-switcher apply <id>` from a terminal (which uses `sudo`).
- **Window layout:** The GTK3 switcher tiles cleanly as a full i3 window by default; add `for_window [class="I3-rice-switcher"] floating enable, move position center` in `core.conf` only if you want floating mode.
- **Custom fonts look small or oversized on 150% DPI displays:** Ensure `xsettingsd.conf` inside the rice keeps `Xft/DPI 147456` (`144 * 1024`) and `rofi/config.rasi` uses `dpi: 144;`.

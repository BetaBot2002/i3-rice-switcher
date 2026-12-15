# Creating & Adding New Themes (Rices)

Every theme in **i3 Rice Switcher** is a self-contained directory inside `~/.config/i3-rices/<rice-id>/` (or `rices/<rice-id>/` in this repository if contributing upstream).

No Python code changes are required to add a new theme—the switcher discovers any folder containing a valid `rice.toml`.

---

## 1. Fastest Ways to Start a Theme

### Option A: Snapshot Your Active Desktop
If you have already tweaked your live `~/.config` files (colors, Polybar, Picom, Rofi, Alacritty/Kitty, Dunst, wallpaper):

- **GUI:** Click **`+ Snapshot Current`** in the top bar, give it a name and ID, and click **Create Rice**.
- **CLI:**
  ```bash
  i3-rice-switcher new midnight-emerald \
    --name "Midnight Emerald" \
    --tagline "Deep slate with emerald accents" \
    --from-current
  ```

### Option B: Create an Empty Template Skeleton
```bash
i3-rice-switcher new cyber-amber --name "Cyber Amber" --tagline "Amber terminal & neon borders"
```
This creates `~/.config/i3-rices/cyber-amber/` with a valid starter `rice.toml` and `i3-theme.conf`.

---

## 2. Rice Bundle Directory Structure

```text
~/.config/i3-rices/my-theme/
├── rice.toml                   # Required manifest (metadata, colors, packages)
├── i3-theme.conf               # Required i3 theme file (copied to ~/.config/i3/theme.conf)
├── preview.png                 # Recommended 16:9 screenshot or preview image
├── wallpaper.jpg               # Wallpaper image (copied to ~/.config/i3/current-wallpaper)
├── xsettingsd.conf             # Optional GTK/DPI xsettingsd overrides
├── polybar/
│   ├── launch.sh               # Launcher script (copied to ~/.config/polybar/)
│   └── floating_bar/
│       └── config.ini          # Polybar configuration
├── rofi/
│   ├── config.rasi             # Main Rofi config (use ~/.config/... paths, never /home/user/)
│   └── themes/
│       └── theme.rasi          # Included Rofi theme styling
├── picom/
│   ├── launch.sh               # Compositor launcher
│   └── picom.conf              # Blur, corner radius, shadows, opacity rules
├── dunst/
│   └── dunstrc                 # Notification appearance & urgency colors
├── alacritty/
│   └── alacritty.toml          # Alacritty colors, fonts, padding
└── kitty/
    └── kitty.conf              # Optional Kitty configuration
```

> [!TIP]
> Only `rice.toml` and `i3-theme.conf` are strictly mandatory—missing optional subdirectories simply leave those components untouched or keep their previous files. However, for clean switching between very different themes, bundling `polybar/`, `rofi/`, `picom/`, `dunst/dunstrc`, a terminal config, and a wallpaper ensures a cohesive look every time.

---

## 3. `rice.toml` Manifest Reference

```toml
# Unique lowercase slug matching the directory name (a-z, 0-9, '-', '_')
id = "tokyo-night"

# Display title shown in GUI & Rofi
name = "Tokyo Night"

# One-line summary shown under the title
tagline = "Midnight neon skyline with electric sky-blue & violet highlights"

# Technical style breakdown (bar, corners, compositor, terminal)
style = "Floating pill Polybar · 10px rounded · dual_kawase blur · Alacritty + fastfetch"

# Relative path to preview image displayed in the switcher (PNG or JPG)
preview = "preview.png"

# Relative path to wallpaper copied to ~/.config/i3/current-wallpaper
wallpaper = "wallpaper.jpg"

# Hex swatches displayed in the GUI (clickable to copy)
colors = ["#1a1b26", "#24283b", "#414868", "#7aa2f7", "#bb9af7", "#7dcfff", "#9ece6a", "#f7768e", "#c0caf5"]

[packages]
# Official Arch repo packages checked via `pacman -Qq` and installed with `pacman -S --needed`
pacman = ["i3-wm", "polybar", "rofi", "picom", "dunst", "alacritty", "feh", "fastfetch"]

# Optional AUR packages checked via `pacman -Qq` and installed via `yay` or `paru`
aur = []
```

### How Package Dependency Installation Works
1. Whenever you list packages under `[packages].pacman` or `[packages].aur`, `i3-rice-switcher` checks `pacman -Qq` on load.
2. Any missing package immediately shows as a yellow badge (`⬇ pkg (will install)`) in the UI and in `i3-rice-switcher list`.
3. When the user switches to that rice, missing packages are installed **first** (`pkexec pacman -S --needed --noconfirm ...`, followed by `yay`/`paru` for AUR packages).
4. If the user cancels authentication or a package fails to install, the switcher aborts cleanly without altering `~/.config/`.

---

## 4. Required Conventions for `i3-theme.conf`

Your `i3-theme.conf` is included **before** `core.conf` (which defines shared bindings like `$mod`, `bindsym $mod+Return exec $rice_term`, and `i3lock -c $rice_lock`), so every theme should define:

```ini
# Default terminal command launched by Super+Return
set $rice_term alacritty

# Lock screen background hex (no leading '#')
set $rice_lock 1a1b26

# Borders, gaps & i3 client colors
default_border pixel 2
default_floating_border pixel 2
gaps inner 12
gaps outer 6
gaps top 37

client.focused          #7aa2f7 #24283b #c0caf5 #7aa2f7 #7aa2f7
client.focused_inactive #414868 #1a1b26 #c0caf5 #414868 #414868
client.unfocused        #414868 #1a1b26 #565f89 #414868 #414868
client.urgent           #f7768e #f7768e #1a1b26 #f7768e #f7768e
client.background       #1a1b26
```

### Integrating Polybar Switcher Widget
Include `[module/theme]` in your `polybar/floating_bar/config.ini` so users can open the switcher right from the bar:

```ini
[module/theme]
type = custom/text
content = ""
content-foreground = ${colors.primary}
content-padding = 1
click-left = ~/.local/bin/i3-rice-switcher
click-right = ~/.local/bin/i3-rice-switcher --rofi
```

---

## 5. Portability & Quality Checklist

Before sharing your theme or adding it to `rices/`:

1. **No hardcoded usernames:** Never write `/home/alice/.config/...` inside `rofi/config.rasi` or scripts. Always use `~/` or `$HOME`:
   ```rasi
   @theme "~/.config/rofi/themes/my-theme.rasi"
   ```
2. **Executable launch scripts:** Ensure `polybar/launch.sh` and `picom/launch.sh` have execute permissions (`chmod +x`).
3. **16:9 Preview image:** Take a clean desktop screenshot (for example with `maim -u preview.png`) or supply a `1920x1080` preview image (`preview.png` / `preview.jpg`).
4. **Validate before applying or pushing:**
   ```bash
   i3-rice-switcher validate my-theme
   ```
   Confirm `validate` reports `[OK]` with zero errors and zero `/home/` portability warnings, then test switching live:
   ```bash
   i3-rice-switcher apply my-theme
   ```

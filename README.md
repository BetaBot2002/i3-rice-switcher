# i3 Rice Switcher

A **GTK3 + Rofi visual theme/rice switcher for i3wm** on Arch Linux that bundles complete desktop presets (`i3` + `polybar` + `rofi` + `picom` + `dunst` + `alacritty`/`kitty` + `xsettingsd` + wallpaper) and **automatically installs missing `pacman` and AUR dependencies before applying a rice**.

---

## Key Features

- **Visual GTK3 Switcher (`i3-rice-switcher`):**
  - Searchable sidebar with `All` / `Ready` / `Missing Pkgs` filters
  - Live screenshot preview, tagline, and style breakdown
  - Click-to-copy color palette swatches
  - Dependency readiness chips (`pacman` and `AUR`) with confirmation prompt and expandable live install console
  - **1-click `+ Snapshot Current`** dialog to save your current desktop tweaks as a reusable rice
  - Built-in bundle validation (`i3 -C`, `polybar`, `rofi`, `bash -n`) and automatic rollback if validation fails
- **Instant Rofi Quick-Picker (`i3-rice-switcher --rofi`):** Searchable menu with preview thumbnails (`Super + Shift + t`).
- **Modular Full-Environment Switching:** Keeps your hardware, HiDPI scaling, dual-monitor logic, and core shortcuts in `~/.config/i3/core.conf`, while swapping everything per rice — `i3` (`theme.conf` + `theme-post.conf`), `polybar` (or custom GTK/Conky shells via `config/<app>/` + `hooks/`), `rofi`, `picom`, `dunst`, `alacritty`/`kitty`, `gtk-3.0`/`gtk-4.0`, `fonts`/`icons`, `Xresources`, `xsettingsd`, `starship`/shell overrides, and wallpaper — with clean base restoration and process teardown when switching between rices.
- **Automatic Package Resolution:** Checks installed packages via `pacman -Qq`; installs missing official packages via `pkexec` (polkit GUI) / `sudo` and AUR packages via `yay` or `paru` **before** touching live configs.

---

## Included Rices

| ID | Preview | Style | Extra Packages |
| --- | --- | --- | --- |
| `ocean-blue` | ![Ocean Blue](rices/ocean-blue/preview.png) | Midnight-navy & ice-cyan floating pill bar, blur, 12px corners | Core set |
| `everforest-dark` | ![Everforest Dark](rices/everforest-dark/preview.png) | Warm charcoal-forest sage & amber highlights | Core set |
| `catppuccin-mocha` | ![Catppuccin Mocha](rices/catppuccin-mocha/preview.png) | Soothing pastel mauve/sapphire, Kitty terminal | `btop` |
| `tokyo-night` | ![Tokyo Night](rices/tokyo-night/preview.png) | Midnight neon skyline with electric blue & violet | `fastfetch` |
| `nord-frost` | ![Nord Frost](rices/nord-frost/preview.png) | Sharp 0px Arctic slate minimalism, underline bar, no blur | Core set |
| `gruvbox-retro` | ![Gruvbox Retro](rices/gruvbox-retro/preview.png) | Warm retro amber & aqua, bottom Polybar dock | `cava` |

---

## Quick Start

```bash
git clone https://github.com/BetaBot2002/i3-rice-switcher.git
cd i3-rice-switcher
./install.sh
```

If you are setting up the modular `i3` config (`config` -> `theme.conf` + `core.conf`) for the first time, back up or migrate using:

```bash
./install.sh --with-i3-config
i3-msg restart
```

> [!NOTE]
> Full step-by-step instructions live in **[docs/INSTALL.md](docs/INSTALL.md)**.  
> Want to package your own look? See **[docs/CREATING_THEMES.md](docs/CREATING_THEMES.md)**.

---

## Usage

### Shortcuts (with `examples/i3/core.conf`)

| Shortcut | Action |
| --- | --- |
| `Super + t` | Open Rofi thumbnail quick-switcher |
| `Super + Shift + t` | Open full GTK3 Rice Switcher app |
| `Super + /` | Show live searchable keybinding cheatsheet |
| `Super + c` | Clipboard history (`clipmenu` + Rofi) |
| **Polybar ``** | Left-click for GUI switcher · Right-click for Rofi picker |

### CLI Commands

```bash
i3-rice-switcher                 # Launch GTK3 GUI
i3-rice-switcher --rofi          # Launch Rofi thumbnail picker
i3-rice-switcher list            # Show all rices & missing dependencies
i3-rice-switcher info nord-frost # Inspect manifest metadata & packages
i3-rice-switcher apply tokyo-night
i3-rice-switcher validate        # Check every bundle's manifest & configs
i3-rice-switcher new my-rice --from-current
```

---

## Project Layout

```text
i3-rice-switcher/
├── src/i3_rice_switcher/   # Python package (GUI, Rofi picker, installer, validator, CLI)
├── rices/                  # 6 starter rice bundles (rice.toml + component configs + previews)
├── examples/i3/            # Reference split i3 config (config, core.conf, monitor & shortcut scripts)
├── data/                   # .desktop entry and SVG icon
├── docs/                   # Installation & Theme Authoring guides
├── tests/                  # Automated unit & bundle validation tests
├── install.sh              # Local installer script (zero pip dependency required)
└── uninstall.sh            # Clean uninstaller
```

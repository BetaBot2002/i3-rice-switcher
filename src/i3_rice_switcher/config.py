"""Path and environment helpers for i3-rice-switcher."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppPaths:
    """Resolved filesystem paths used by i3-rice-switcher."""

    config_dir: Path
    cache_dir: Path
    i3_dir: Path
    rices_dir: Path
    current_rice_file: Path
    current_wallpaper_file: Path
    backup_dir: Path

    @property
    def home_dir(self) -> Path:
        if self.config_dir == Path.home() / ".config":
            return Path.home()
        return self.config_dir.parent

    @property
    def data_dir(self) -> Path:
        if self.config_dir == Path.home() / ".config":
            return Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
        return self.config_dir.parent / "share"

    @property
    def fonts_dir(self) -> Path:
        return self.data_dir / "fonts"

    @property
    def icons_dir(self) -> Path:
        return self.data_dir / "icons"

    @property
    def i3_post_file(self) -> Path:
        return self.i3_dir / "theme-post.conf"

    @property
    def i3_scripts_dir(self) -> Path:
        return self.i3_dir / "rice-scripts"

    @property
    def xresources_theme_file(self) -> Path:
        return self.i3_dir / "theme.Xresources"

    @property
    def shell_env_file(self) -> Path:
        return self.i3_dir / "rice-shell.sh"

    @property
    def starship_enabled_file(self) -> Path:
        return self.i3_dir / "starship-enabled"

    @property
    def starship_config_file(self) -> Path:
        return self.config_dir / "starship.toml"

    @property
    def state_dir(self) -> Path:
        return self.cache_dir / "i3-rice-switcher"

    @property
    def base_overlays_dir(self) -> Path:
        return self.state_dir / "base-overlays"

    @property
    def managed_state_file(self) -> Path:
        return self.state_dir / "managed-state.json"

    @classmethod
    def from_env(cls) -> "AppPaths":
        home = Path.home()
        config_dir = Path(os.environ.get("XDG_CONFIG_HOME") or (home / ".config"))
        cache_dir = Path(os.environ.get("XDG_CACHE_HOME") or (home / ".cache"))
        i3_dir = config_dir / "i3"
        rices_dir = Path(os.environ.get("I3_RICES_DIR") or (config_dir / "i3-rices"))
        return cls(
            config_dir=config_dir,
            cache_dir=cache_dir,
            i3_dir=i3_dir,
            rices_dir=rices_dir,
            current_rice_file=i3_dir / "current-rice",
            current_wallpaper_file=i3_dir / "current-wallpaper",
            backup_dir=cache_dir / "i3-rice-switcher" / "backup-last",
        )


def runtime_env() -> dict[str, str]:
    """Return a copy of the process environment with a sensible DISPLAY fallback."""
    env = os.environ.copy()
    env.setdefault("DISPLAY", ":0")
    return env

"""Data models for i3 Rice Switcher."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

VALID_RICE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")


@dataclass
class Rice:
    """Represents one self-contained rice bundle and its runtime package status."""

    rice_id: str
    path: Path
    name: str
    tagline: str
    style: str
    preview_path: Path | None
    wallpaper_path: Path | None
    colors: list[str]
    pacman_pkgs: list[str]
    aur_pkgs: list[str]
    missing_pacman: list[str]
    missing_aur: list[str]
    is_active: bool
    stop_processes: list[str] = field(default_factory=list)
    stop_patterns: list[str] = field(default_factory=list)
    has_polybar: bool = True

    @property
    def all_packages(self) -> list[str]:
        return [*self.pacman_pkgs, *self.aur_pkgs]

    @property
    def all_missing(self) -> list[str]:
        return [*self.missing_pacman, *self.missing_aur]


@dataclass
class ValidationResult:
    """Structured result from validating a rice bundle."""

    rice_id: str
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checks_run: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

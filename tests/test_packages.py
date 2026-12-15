"""Tests for package inspection and transactional dependency installation."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from i3_rice_switcher.models import Rice
from i3_rice_switcher.packages import install_missing_packages


def _dummy_rice(pacman: list[str] | None = None, aur: list[str] | None = None) -> Rice:
    return Rice(
        rice_id="demo",
        path=Path("/tmp/demo"),
        name="Demo",
        tagline="Demo rice",
        style="",
        preview_path=None,
        wallpaper_path=None,
        colors=[],
        pacman_pkgs=pacman or [],
        aur_pkgs=aur or [],
        missing_pacman=pacman or [],
        missing_aur=aur or [],
        is_active=False,
    )


class PackageTests(unittest.TestCase):
    def test_noop_when_all_packages_present(self) -> None:
        rice = _dummy_rice(pacman=["polybar"], aur=[])
        with mock.patch(
            "i3_rice_switcher.packages.get_installed_packages",
            return_value={"polybar", "rofi"},
        ):
            ok, err = install_missing_packages(rice)
        self.assertTrue(ok)
        self.assertEqual(err, "")

    def test_missing_aur_helper_aborts_cleanly(self) -> None:
        rice = _dummy_rice(pacman=[], aur=["some-aur-pkg"])
        with (
            mock.patch("i3_rice_switcher.packages.get_installed_packages", return_value=set()),
            mock.patch("i3_rice_switcher.packages.find_aur_helper", return_value=None),
        ):
            ok, err = install_missing_packages(rice)
        self.assertFalse(ok)
        self.assertIn("AUR helper", err)

    def test_aborts_if_post_install_verification_still_missing(self) -> None:
        rice = _dummy_rice(pacman=["btop"])
        with (
            mock.patch("i3_rice_switcher.packages.get_installed_packages", return_value=set()),
            mock.patch("i3_rice_switcher.packages._pacman_prefix", return_value=["pkexec"]),
            mock.patch("i3_rice_switcher.packages._run_streaming", return_value=(True, "")),
        ):
            ok, err = install_missing_packages(rice)
        self.assertFalse(ok)
        self.assertIn("btop", err)


if __name__ == "__main__":
    unittest.main()

"""Validation suite for every bundled rice shipped in rices/."""

from __future__ import annotations

import shutil
import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "src"))

from i3_rice_switcher.config import AppPaths
from i3_rice_switcher.switcher import load_rices, validate_rice


class BundledRicesTests(unittest.TestCase):
    def test_all_six_bundled_rices_are_valid_and_portable(self) -> None:
        paths = AppPaths(
            config_dir=ROOT_DIR / "examples",
            cache_dir=Path("/tmp"),
            i3_dir=ROOT_DIR / "examples" / "i3",
            rices_dir=ROOT_DIR / "rices",
            current_rice_file=ROOT_DIR / "examples" / "i3" / "current-rice",
            current_wallpaper_file=ROOT_DIR / "examples" / "i3" / "current-wallpaper",
            backup_dir=Path("/tmp/i3-rice-switcher-test-bak"),
        )
        rices = load_rices(paths, installed_pkgs=set())
        expected = {
            "ocean-blue",
            "everforest-dark",
            "catppuccin-mocha",
            "tokyo-night",
            "nord-frost",
            "gruvbox-retro",
        }
        self.assertEqual({r.rice_id for r in rices}, expected)

        for rice in rices:
            res = validate_rice(
                rice,
                paths=paths,
                check_live_tools=bool(shutil.which("i3")),
            )
            self.assertTrue(res.ok, f"{rice.rice_id} failed: {res.errors}")
            self.assertEqual(res.warnings, [], f"{rice.rice_id} warnings: {res.warnings}")
            self.assertIsNotNone(rice.preview_path, f"{rice.rice_id} missing preview")
            self.assertIsNotNone(rice.wallpaper_path, f"{rice.rice_id} missing wallpaper")


if __name__ == "__main__":
    unittest.main()

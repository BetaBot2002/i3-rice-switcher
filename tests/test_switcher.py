"""Tests for rice discovery, switching, rollback, and scaffolding."""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from i3_rice_switcher.config import AppPaths
from i3_rice_switcher.switcher import apply_rice, create_rice_bundle, load_rices, validate_rice


def _make_paths(root: Path) -> AppPaths:
    cfg = root / "config"
    cache = root / "cache"
    i3 = cfg / "i3"
    rices = cfg / "i3-rices"
    cfg.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    i3.mkdir(parents=True, exist_ok=True)
    rices.mkdir(parents=True, exist_ok=True)
    return AppPaths(
        config_dir=cfg,
        cache_dir=cache,
        i3_dir=i3,
        rices_dir=rices,
        current_rice_file=i3 / "current-rice",
        current_wallpaper_file=i3 / "current-wallpaper",
        backup_dir=cache / "i3-rice-switcher" / "backup-last",
    )


class SwitcherTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.paths = _make_paths(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_create_list_validate_and_apply_isolated(self) -> None:
        create_rice_bundle("alpha-theme", name="Alpha Theme", paths=self.paths)
        create_rice_bundle("beta-theme", name="Beta Theme", paths=self.paths)
        beta_sh = self.paths.rices_dir / "beta-theme" / "polybar" / "launch.sh"
        beta_sh.parent.mkdir(parents=True, exist_ok=True)
        beta_sh.write_text("#!/usr/bin/env bash\necho ok\n", encoding="utf-8")
        beta_sh.chmod(0o644)

        self.paths.current_rice_file.write_text("beta-theme\n", encoding="utf-8")
        rices = load_rices(self.paths, installed_pkgs={"i3-wm", "polybar", "rofi", "picom", "dunst", "alacritty", "feh"})
        self.assertEqual([r.rice_id for r in rices], ["beta-theme", "alpha-theme"])
        self.assertTrue(rices[0].is_active)
        self.assertEqual(rices[0].all_missing, [])

        alpha = rices[1]
        ok, err = apply_rice(alpha, paths=self.paths, reload_session=False, install_deps=False)
        self.assertTrue(ok, err)
        self.assertEqual(self.paths.current_rice_file.read_text().strip(), "alpha-theme")
        self.assertTrue((self.paths.i3_dir / "theme.conf").is_file())

        # Re-apply beta and check executable permission bit restoration on .sh
        beta = load_rices(self.paths, installed_pkgs=set())[1]
        ok2, err2 = apply_rice(beta, paths=self.paths, reload_session=False, install_deps=False)
        self.assertTrue(ok2, err2)
        installed_sh = self.paths.config_dir / "polybar" / "launch.sh"
        self.assertTrue(bool(installed_sh.stat().st_mode & 0o111))

    def test_rollback_when_i3_validation_fails(self) -> None:
        # Seed known-good theme
        (self.paths.i3_dir / "config").write_text("include ~/.config/i3/theme.conf\n", encoding="utf-8")
        (self.paths.i3_dir / "theme.conf").write_text("# KNOWN GOOD\n", encoding="utf-8")
        self.paths.current_rice_file.write_text("good-rice\n", encoding="utf-8")

        bad_dir = create_rice_bundle("bad-rice", paths=self.paths)
        (bad_dir / "i3-theme.conf").write_text("THIS IS INVALID\n", encoding="utf-8")
        bad = load_rices(self.paths, installed_pkgs=set())[0]

        fake_proc = mock.Mock(returncode=1, stderr="syntax error", stdout="")
        with (
            mock.patch("i3_rice_switcher.switcher.shutil.which", return_value="/usr/bin/i3"),
            mock.patch("i3_rice_switcher.switcher.subprocess.run", return_value=fake_proc),
        ):
            ok, err = apply_rice(bad, paths=self.paths, reload_session=False, install_deps=False)

        self.assertFalse(ok)
        self.assertIn("i3 config validation failed", err)
        self.assertEqual((self.paths.i3_dir / "theme.conf").read_text(), "# KNOWN GOOD\n")
        self.assertEqual(self.paths.current_rice_file.read_text().strip(), "good-rice")

    def test_snapshot_sanitizes_home_paths(self) -> None:
        (self.paths.i3_dir / "theme.conf").write_text("# Custom\n", encoding="utf-8")
        rofi_dir = self.paths.config_dir / "rofi"
        rofi_dir.mkdir(parents=True, exist_ok=True)
        (rofi_dir / "config.rasi").write_text(
            f'@theme "{Path.home()}/.config/rofi/themes/demo.rasi"\n',
            encoding="utf-8",
        )
        dest = create_rice_bundle("snap-demo", from_current=True, paths=self.paths)
        copied_rasi = (dest / "rofi" / "config.rasi").read_text()
        self.assertIn('@theme "~/.config/rofi/themes/demo.rasi"', copied_rasi)
        self.assertNotIn(str(Path.home()), copied_rasi)

        rice = load_rices(self.paths, installed_pkgs=set())[0]
        res = validate_rice(rice, paths=self.paths, check_live_tools=False)
        self.assertTrue(res.ok)
        self.assertEqual(res.warnings, ["No preview image found (add preview.png or preview.jpg)."])

    def test_invalid_or_duplicate_id_rejected(self) -> None:
        with self.assertRaises(ValueError):
            create_rice_bundle("Invalid Space!", paths=self.paths)
        create_rice_bundle("dup-rice", paths=self.paths)
        with self.assertRaises(FileExistsError):
            create_rice_bundle("dup-rice", paths=self.paths)

    def test_starship_toggled_only_for_rices_that_mention_it(self) -> None:
        plain_dir = create_rice_bundle("plain-rice", paths=self.paths)
        star_dir = create_rice_bundle("star-rice", paths=self.paths)
        (star_dir / "rice.toml").write_text(
            (star_dir / "rice.toml").read_text(encoding="utf-8").replace(
                '"feh"]',
                '"feh", "starship"]',
            ),
            encoding="utf-8",
        )
        (star_dir / "starship.toml").write_text('format = "$directory"\n', encoding="utf-8")

        rices = {r.rice_id: r for r in load_rices(self.paths, installed_pkgs=set())}
        ok, err = apply_rice(rices["star-rice"], paths=self.paths, reload_session=False, install_deps=False)
        self.assertTrue(ok, err)
        self.assertTrue(self.paths.starship_enabled_file.is_file())
        self.assertEqual(self.paths.starship_config_file.read_text(encoding="utf-8"), 'format = "$directory"\n')

        ok2, err2 = apply_rice(rices["plain-rice"], paths=self.paths, reload_session=False, install_deps=False)
        self.assertTrue(ok2, err2)
        self.assertFalse(self.paths.starship_enabled_file.exists())

        # Rollback restores previous starship state (from star-rice -> failing plain-rice, and plain-rice -> failing star-rice)
        (self.paths.i3_dir / "config").write_text("include ~/.config/i3/theme.conf\n", encoding="utf-8")
        apply_rice(rices["star-rice"], paths=self.paths, reload_session=False, install_deps=False)
        self.assertTrue(self.paths.starship_enabled_file.is_file())
        (plain_dir / "i3-theme.conf").write_text("INVALID\n", encoding="utf-8")
        fake_proc = mock.Mock(returncode=1, stderr="syntax error", stdout="")
        with (
            mock.patch("i3_rice_switcher.switcher.shutil.which", return_value="/usr/bin/i3"),
            mock.patch("i3_rice_switcher.switcher.subprocess.run", return_value=fake_proc),
        ):
            ok3, _ = apply_rice(rices["plain-rice"], paths=self.paths, reload_session=False, install_deps=False)
        self.assertFalse(ok3)
        self.assertTrue(self.paths.starship_enabled_file.is_file())

        (plain_dir / "i3-theme.conf").write_text("# Valid\n", encoding="utf-8")
        apply_rice(rices["plain-rice"], paths=self.paths, reload_session=False, install_deps=False)
        self.assertFalse(self.paths.starship_enabled_file.exists())
        with (
            mock.patch("i3_rice_switcher.switcher.shutil.which", return_value="/usr/bin/i3"),
            mock.patch("i3_rice_switcher.switcher.subprocess.run", return_value=fake_proc),
        ):
            ok4, _ = apply_rice(rices["star-rice"], paths=self.paths, reload_session=False, install_deps=False)
        self.assertFalse(ok4)
        self.assertFalse(self.paths.starship_enabled_file.exists())


if __name__ == "__main__":
    unittest.main()

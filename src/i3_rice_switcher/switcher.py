"""Rice bundle discovery, validation, atomic switching, and scaffolding."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

from .config import AppPaths, runtime_env
from .models import VALID_RICE_ID_RE, Rice, ValidationResult
from .packages import LogCallback, get_installed_packages, install_missing_packages

_FILE_TARGETS = (
    ("i3-theme.conf", ("i3", "theme.conf")),
    ("xsettingsd.conf", ("i3", "xsettingsd.conf")),
    ("dunst/dunstrc", ("dunst", "dunstrc")),
    ("alacritty/alacritty.toml", ("alacritty", "alacritty.toml")),
    ("kitty/kitty.conf", ("kitty", "kitty.conf")),
)

_DIR_TARGETS = (
    ("polybar", "polybar"),
    ("rofi", "rofi"),
    ("picom", "picom"),
)


def notify(summary: str, body: str = "", urgency: str = "normal") -> None:
    """Send a desktop notification when notify-send is available."""
    if shutil.which("notify-send"):
        subprocess.run(
            ["notify-send", "-u", urgency, "-a", "i3 Rice Switcher", summary, body],
            env=runtime_env(),
            check=False,
        )


def get_current_rice_id(paths: AppPaths | None = None) -> str:
    """Read the currently active rice ID, or empty string if unset."""
    resolved = paths or AppPaths.from_env()
    if resolved.current_rice_file.is_file():
        return resolved.current_rice_file.read_text(encoding="utf-8").strip()
    return ""


def _resolve_optional_file(base: Path, rel: str | None) -> Path | None:
    if not rel:
        return None
    candidate = base / rel
    return candidate if candidate.is_file() else None


def load_rices(
    paths: AppPaths | None = None,
    installed_pkgs: set[str] | None = None,
) -> list[Rice]:
    """Scan `rices_dir` for valid `rice.toml` manifests and compute install status."""
    resolved = paths or AppPaths.from_env()
    if not resolved.rices_dir.is_dir():
        return []

    installed = get_installed_packages() if installed_pkgs is None else installed_pkgs
    active_id = get_current_rice_id(resolved)
    rices: list[Rice] = []

    for entry in sorted(resolved.rices_dir.iterdir()):
        manifest = entry / "rice.toml"
        if not entry.is_dir() or not manifest.is_file():
            continue

        with manifest.open("rb") as handle:
            data = tomllib.load(handle)

        rice_id = str(data.get("id", entry.name))
        pkgs = data.get("packages", {})
        pacman_pkgs = [str(p) for p in pkgs.get("pacman", [])]
        aur_pkgs = [str(p) for p in pkgs.get("aur", [])]

        preview_path = _resolve_optional_file(entry, data.get("preview"))
        if preview_path is None:
            for fallback in ("preview.png", "preview.jpg", "wallpaper.jpg", "wallpaper.png"):
                preview_path = _resolve_optional_file(entry, fallback)
                if preview_path:
                    break

        wallpaper_path = _resolve_optional_file(entry, data.get("wallpaper"))
        rices.append(
            Rice(
                rice_id=rice_id,
                path=entry,
                name=str(data.get("name", rice_id)),
                tagline=str(data.get("tagline", "")),
                style=str(data.get("style", "")),
                preview_path=preview_path,
                wallpaper_path=wallpaper_path,
                colors=[str(c) for c in data.get("colors", [])],
                pacman_pkgs=pacman_pkgs,
                aur_pkgs=aur_pkgs,
                missing_pacman=[p for p in pacman_pkgs if p not in installed],
                missing_aur=[p for p in aur_pkgs if p not in installed],
                is_active=(rice_id == active_id),
            )
        )

    rices.sort(key=lambda r: (not r.is_active, r.name.lower()))
    return rices


def rice_uses_starship(rice: Rice) -> bool:
    """Return True if the rice declares starship in packages or bundles a starship.toml."""
    if any(pkg.lower() == "starship" for pkg in rice.all_packages):
        return True
    return _resolve_starship_config(rice.path) is not None


def _resolve_starship_config(rice_path: Path) -> Path | None:
    for rel in ("starship.toml", "starship/starship.toml"):
        candidate = rice_path / rel
        if candidate.is_file():
            return candidate
    return None


def _sync_dir(src: Path, dst: Path) -> None:
    if not src.is_dir():
        return
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    for script in dst.rglob("*.sh"):
        script.chmod(script.stat().st_mode | 0o111)


def _copy_file(src: Path, dst: Path) -> None:
    if not src.is_file():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def _backup_live_configs(paths: AppPaths) -> None:
    if paths.backup_dir.exists():
        shutil.rmtree(paths.backup_dir)
    paths.backup_dir.mkdir(parents=True, exist_ok=True)

    for _, rel_parts in _FILE_TARGETS:
        live = paths.config_dir.joinpath(*rel_parts)
        if live.is_file():
            _copy_file(live, paths.backup_dir.joinpath(*rel_parts))
    for _, rel_dir in _DIR_TARGETS:
        live_dir = paths.config_dir / rel_dir
        if live_dir.is_dir():
            _sync_dir(live_dir, paths.backup_dir / rel_dir)
    for extra in (
        paths.current_wallpaper_file,
        paths.current_rice_file,
        paths.starship_enabled_file,
    ):
        if extra.is_file():
            _copy_file(extra, paths.backup_dir / "i3" / extra.name)
    if paths.starship_config_file.is_file():
        _copy_file(paths.starship_config_file, paths.backup_dir / "starship.toml")


def _restore_live_configs(paths: AppPaths) -> None:
    if not paths.backup_dir.is_dir():
        return
    for _, rel_parts in _FILE_TARGETS:
        bak = paths.backup_dir.joinpath(*rel_parts)
        if bak.is_file():
            _copy_file(bak, paths.config_dir.joinpath(*rel_parts))
    for _, rel_dir in _DIR_TARGETS:
        bak_dir = paths.backup_dir / rel_dir
        if bak_dir.is_dir():
            _sync_dir(bak_dir, paths.config_dir / rel_dir)
    for extra_name, target in (
        ("current-wallpaper", paths.current_wallpaper_file),
        ("current-rice", paths.current_rice_file),
        ("starship-enabled", paths.starship_enabled_file),
    ):
        bak_extra = paths.backup_dir / "i3" / extra_name
        if bak_extra.is_file():
            _copy_file(bak_extra, target)
        elif extra_name == "starship-enabled":
            target.unlink(missing_ok=True)
    bak_starship = paths.backup_dir / "starship.toml"
    if bak_starship.is_file():
        _copy_file(bak_starship, paths.starship_config_file)


def validate_rice(
    rice: Rice,
    paths: AppPaths | None = None,
    check_live_tools: bool = True,
) -> ValidationResult:
    """Validate bundle structure, portability, and optional live tool syntax."""
    resolved = paths or AppPaths.from_env()
    result = ValidationResult(rice_id=rice.rice_id)

    if not VALID_RICE_ID_RE.match(rice.rice_id):
        result.errors.append(
            f"Invalid rice id '{rice.rice_id}': use lowercase letters, numbers, '-' or '_'."
        )

    theme_file = rice.path / "i3-theme.conf"
    if not theme_file.is_file():
        result.errors.append("Missing required i3-theme.conf.")

    if not rice.preview_path:
        result.warnings.append("No preview image found (add preview.png or preview.jpg).")

    for rasi in rice.path.glob("rofi/**/*.rasi"):
        content = rasi.read_text(encoding="utf-8", errors="ignore")
        if "/home/" in content:
            result.warnings.append(
                f"{rasi.relative_to(rice.path)} contains a hardcoded '/home/' path; prefer '~/'."
            )

    if not check_live_tools:
        return result

    core_conf = resolved.i3_dir / "core.conf"
    if shutil.which("i3") and theme_file.is_file():
        with tempfile.NamedTemporaryFile("w", suffix=".conf", delete=False) as tmp:
            tmp.write(f"include {theme_file}\n")
            if core_conf.is_file():
                tmp.write(f"include {core_conf}\n")
            tmp_path = Path(tmp.name)
        try:
            proc = subprocess.run(
                ["i3", "-C", "-c", str(tmp_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            result.checks_run.append("i3")
            if proc.returncode != 0:
                result.errors.append(f"i3 config check failed: {proc.stderr or proc.stdout}".strip())
        finally:
            tmp_path.unlink(missing_ok=True)

    polybar_ini = rice.path / "polybar" / "floating_bar" / "config.ini"
    if shutil.which("polybar") and polybar_ini.is_file():
        proc = subprocess.run(
            ["polybar", "-c", str(polybar_ini), "--dump=modules-right", "example"],
            capture_output=True,
            text=True,
            check=False,
        )
        result.checks_run.append("polybar")
        if proc.returncode != 0:
            result.errors.append(f"polybar config check failed: {proc.stderr or proc.stdout}".strip())

    rofi_cfg = rice.path / "rofi" / "config.rasi"
    if shutil.which("rofi") and rofi_cfg.is_file():
        # Verify with the bundle's theme directory in place when possible
        proc = subprocess.run(
            ["rofi", "-config", str(rofi_cfg), "-dump-theme"],
            capture_output=True,
            text=True,
            check=False,
        )
        result.checks_run.append("rofi")
        if proc.returncode != 0:
            result.warnings.append(f"rofi theme check returned non-zero: {proc.stderr.strip()}")

    scripts = list(rice.path.glob("**/*.sh"))
    if scripts and shutil.which("bash"):
        proc = subprocess.run(
            ["bash", "-n", *(str(s) for s in scripts)],
            capture_output=True,
            text=True,
            check=False,
        )
        result.checks_run.append("bash")
        if proc.returncode != 0:
            result.errors.append(f"Shell syntax error: {proc.stderr.strip()}")

    return result


def apply_rice(
    rice: Rice,
    paths: AppPaths | None = None,
    log_cb: LogCallback | None = None,
    reload_session: bool = True,
    install_deps: bool = True,
) -> tuple[bool, str]:
    """Install missing dependencies if needed, sync files safely, and reload i3."""
    resolved = paths or AppPaths.from_env()

    if install_deps:
        ok, err = install_missing_packages(rice, log_cb=log_cb)
        if not ok:
            return False, err

    theme_src = rice.path / "i3-theme.conf"
    if not theme_src.is_file():
        return False, f"Missing required theme file: {theme_src}"

    if log_cb:
        log_cb(f"Backing up current config and applying '{rice.name}'...")

    resolved.i3_dir.mkdir(parents=True, exist_ok=True)
    _backup_live_configs(resolved)

    try:
        for src_rel, dst_parts in _FILE_TARGETS:
            _copy_file(rice.path / src_rel, resolved.config_dir.joinpath(*dst_parts))
        for src_dir, dst_dir in _DIR_TARGETS:
            _sync_dir(rice.path / src_dir, resolved.config_dir / dst_dir)

        if rice.wallpaper_path and rice.wallpaper_path.is_file():
            _copy_file(rice.wallpaper_path, resolved.current_wallpaper_file)

        starship_src = _resolve_starship_config(rice.path)
        if starship_src is not None:
            _copy_file(starship_src, resolved.starship_config_file)

        if rice_uses_starship(rice):
            resolved.starship_enabled_file.write_text(rice.rice_id + "\n", encoding="utf-8")
        else:
            resolved.starship_enabled_file.unlink(missing_ok=True)

        resolved.current_rice_file.write_text(rice.rice_id + "\n", encoding="utf-8")

        i3_entry = resolved.i3_dir / "config"
        if shutil.which("i3") and i3_entry.is_file():
            check = subprocess.run(
                ["i3", "-C", "-c", str(i3_entry)],
                capture_output=True,
                text=True,
                check=False,
            )
            if check.returncode != 0:
                raise RuntimeError(f"i3 config validation failed:\n{check.stderr or check.stdout}")
    except Exception as exc:
        if log_cb:
            log_cb("Validation failed — restoring previous rice configuration...")
        _restore_live_configs(resolved)
        return False, str(exc)

    if reload_session:
        env = runtime_env()
        if log_cb:
            log_cb("Reloading dunst, compositor, wallpaper, Polybar, and i3...")
        if shutil.which("dunst"):
            subprocess.run(["pkill", "-x", "dunst"], check=False)
            subprocess.Popen(
                ["dunst"],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        if shutil.which("i3-msg"):
            restart = subprocess.run(
                ["i3-msg", "restart"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            if restart.returncode != 0:
                return (
                    False,
                    f"Configs applied, but i3-msg restart returned {restart.returncode}: "
                    f"{restart.stderr}",
                )

    notify(f"Rice switched: {rice.name}", rice.tagline or rice.style)
    if log_cb:
        log_cb(f"Done! Active rice is now {rice.name}.")
    return True, ""


def _sanitize_portable_text(text: str) -> str:
    home_str = str(Path.home())
    if home_str and home_str in text:
        return text.replace(home_str, "~")
    return text


def create_rice_bundle(
    rice_id: str,
    name: str | None = None,
    tagline: str = "Custom i3wm rice theme",
    from_current: bool = False,
    paths: AppPaths | None = None,
) -> Path:
    """Create a new rice bundle skeleton or snapshot the currently active setup."""
    resolved = paths or AppPaths.from_env()
    if not VALID_RICE_ID_RE.match(rice_id):
        raise ValueError(
            f"Invalid rice id '{rice_id}': use lowercase letters, digits, '-' or '_'."
        )

    dest = resolved.rices_dir / rice_id
    if dest.exists():
        raise FileExistsError(f"Rice directory already exists: {dest}")

    display_name = name or rice_id.replace("-", " ").replace("_", " ").title()
    dest.mkdir(parents=True, exist_ok=False)

    if from_current:
        for src_rel, live_parts in _FILE_TARGETS:
            live = resolved.config_dir.joinpath(*live_parts)
            if live.is_file():
                _copy_file(live, dest / src_rel)
        for bundle_dir, live_dir in _DIR_TARGETS:
            live_path = resolved.config_dir / live_dir
            if live_path.is_dir():
                _sync_dir(live_path, dest / bundle_dir)

        for rasi in dest.glob("rofi/**/*.rasi"):
            updated = _sanitize_portable_text(rasi.read_text(encoding="utf-8", errors="ignore"))
            rasi.write_text(updated, encoding="utf-8")

        if resolved.current_wallpaper_file.is_file():
            _copy_file(resolved.current_wallpaper_file, dest / "wallpaper.jpg")
            _copy_file(resolved.current_wallpaper_file, dest / "preview.jpg")
        if resolved.starship_enabled_file.is_file() and resolved.starship_config_file.is_file():
            _copy_file(resolved.starship_config_file, dest / "starship.toml")
        wallpaper_field = "wallpaper.jpg"
        preview_field = "preview.jpg"
        extra_pkgs = '", "starship' if resolved.starship_enabled_file.is_file() else ""
    else:
        (dest / "i3-theme.conf").write_text(
            f"# {display_name} i3 theme\n"
            "set $rice_term alacritty\n"
            "set $rice_lock 1e1e2e\n\n"
            "set $bg       #1e1e2e\n"
            "set $bg_alt   #313244\n"
            "set $fg       #cdd6f4\n"
            "set $accent   #89b4fa\n"
            "set $inactive #45475a\n"
            "set $urgent   #f38ba8\n\n"
            "default_border pixel 2\n"
            "default_floating_border pixel 2\n"
            "gaps inner 12\n"
            "gaps outer 6\n"
            "gaps top 37\n\n"
            "client.focused          $accent   $bg_alt   $fg      $accent    $accent\n"
            "client.focused_inactive $inactive $bg       $fg      $inactive  $inactive\n"
            "client.unfocused        $inactive $bg       #a6adc8  $inactive  $inactive\n"
            "client.urgent           $urgent   $urgent   $bg      $urgent    $urgent\n"
            "client.background       $bg\n",
            encoding="utf-8",
        )
        wallpaper_field = ""
        preview_field = ""
        extra_pkgs = ""

    manifest = (
        f'id = "{rice_id}"\n'
        f'name = "{display_name}"\n'
        f'tagline = "{tagline}"\n'
        f'style = "Custom i3wm theme"\n'
        f'preview = "{preview_field}"\n'
        f'wallpaper = "{wallpaper_field}"\n'
        'colors = ["#1e1e2e", "#313244", "#45475a", "#89b4fa", "#a6e3a1", "#cdd6f4"]\n\n'
        "[packages]\n"
        f'pacman = ["i3-wm", "polybar", "rofi", "picom", "dunst", "alacritty", "feh"{extra_pkgs}]\n'
        "aur = []\n"
    )
    (dest / "rice.toml").write_text(manifest, encoding="utf-8")
    return dest

"""Rice bundle discovery, validation, atomic switching, and scaffolding."""

from __future__ import annotations

import ast
import json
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
)

_DIR_TARGETS = (
    ("polybar", ("polybar",)),
    ("rofi", ("rofi",)),
    ("picom", ("picom",)),
    ("dunst", ("dunst",)),
    ("alacritty", ("alacritty",)),
    ("kitty", ("kitty",)),
    ("scripts", ("i3", "rice-scripts")),
)

_OPTIONAL_CONFIG_DIRS = ("gtk-3.0", "gtk-4.0", "conky", "cava", "fish", "zsh")
_CORE_MANAGED_DIRS = {"i3", "polybar", "rofi", "picom", "dunst", "alacritty", "kitty"}
_RESETTABLE_DIR_TARGETS = {("polybar",), ("i3", "rice-scripts")}
_PORTABILITY_SUFFIXES = (".rasi", ".conf", ".sh", ".css")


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
        lifecycle = data.get("lifecycle", {})
        stop_processes = [str(p) for p in lifecycle.get("stop_processes", [])]
        stop_patterns = [str(p) for p in lifecycle.get("stop_patterns", [])]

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
                stop_processes=stop_processes,
                stop_patterns=stop_patterns,
                has_polybar=(entry / "polybar").is_dir(),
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


def _resolve_shell_env(rice_path: Path) -> Path | None:
    for rel in ("shell.sh", "shell/env.sh"):
        candidate = rice_path / rel
        if candidate.is_file():
            return candidate
    return None


def _sync_dir(src: Path, dst: Path) -> None:
    if not src.is_dir():
        return
    if dst.exists() or dst.is_symlink():
        if dst.is_symlink() or dst.is_file():
            dst.unlink()
        else:
            shutil.rmtree(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst)
    for script in dst.rglob("*.sh"):
        script.chmod(script.stat().st_mode | 0o111)
    for script in dst.rglob("*.py"):
        if script.read_text(encoding="utf-8", errors="ignore").startswith("#!"):
            script.chmod(script.stat().st_mode | 0o111)


def _remove_path(path: Path) -> None:
    if not (path.exists() or path.is_symlink()):
        return
    if path.is_symlink() or path.is_file():
        path.unlink()
    else:
        shutil.rmtree(path)


def _copy_file(src: Path, dst: Path) -> None:
    if not src.is_file():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def _discover_overlays(rice: Rice, paths: AppPaths) -> dict[str, tuple[Path, Path]]:
    """Return `{overlay_key: (src_path, dst_path)}` for extended rice layers."""
    overlays: dict[str, tuple[Path, Path]] = {}

    for dirname in _OPTIONAL_CONFIG_DIRS:
        src = rice.path / dirname
        if src.is_dir():
            overlays[f"config/{dirname}"] = (src, paths.config_dir / dirname)

    extra_cfg = rice.path / "config"
    if extra_cfg.is_dir():
        for entry in sorted(extra_cfg.iterdir()):
            if entry.is_dir() and entry.name not in _CORE_MANAGED_DIRS:
                overlays[f"config/{entry.name}"] = (entry, paths.config_dir / entry.name)

    fonts_src = rice.path / "fonts"
    if fonts_src.is_dir():
        overlays[f"fonts/i3-rice-{rice.rice_id}"] = (
            fonts_src,
            paths.fonts_dir / f"i3-rice-{rice.rice_id}",
        )

    icons_src = rice.path / "icons"
    if icons_src.is_dir():
        for entry in sorted(icons_src.iterdir()):
            if entry.is_dir():
                overlays[f"icons/{entry.name}"] = (entry, paths.icons_dir / entry.name)

    home_src = rice.path / "home"
    if home_src.is_dir():
        for entry in sorted(home_src.iterdir()):
            if entry.is_file():
                overlays[f"home/{entry.name}"] = (entry, paths.home_dir / entry.name)

    return overlays


def _overlay_target_from_key(key: str, paths: AppPaths) -> Path | None:
    kind, _, rel = key.partition("/")
    if not rel:
        return None
    if kind == "config":
        return paths.config_dir / rel
    if kind == "fonts":
        return paths.fonts_dir / rel
    if kind == "icons":
        return paths.icons_dir / rel
    if kind == "home":
        return paths.home_dir / rel
    return None


def _load_managed_state(paths: AppPaths) -> dict:
    if not paths.managed_state_file.is_file():
        return {}
    try:
        return json.loads(paths.managed_state_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_managed_state(paths: AppPaths, state: dict) -> None:
    paths.state_dir.mkdir(parents=True, exist_ok=True)
    tmp = paths.managed_state_file.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    os.replace(tmp, paths.managed_state_file)


def _snapshot_base_overlay(key: str, dst: Path, paths: AppPaths) -> bool:
    """Preserve user's original pre-rice file/dir in base_overlays_dir before first override."""
    base_copy = paths.base_overlays_dir / key
    if dst.is_dir():
        _sync_dir(dst, base_copy)
        return True
    if dst.is_file():
        _copy_file(dst, base_copy)
        return True
    return False


def _restore_base_overlay(key: str, dst: Path, had_base: bool, paths: AppPaths) -> None:
    base_copy = paths.base_overlays_dir / key
    _remove_path(dst)
    if had_base:
        if base_copy.is_dir():
            _sync_dir(base_copy, dst)
        elif base_copy.is_file():
            _copy_file(base_copy, dst)
    _remove_path(base_copy)


def _backup_live_configs(paths: AppPaths, extra_keys: set[str] | None = None) -> None:
    if paths.backup_dir.exists():
        shutil.rmtree(paths.backup_dir)
    paths.backup_dir.mkdir(parents=True, exist_ok=True)

    for _, rel_parts in _FILE_TARGETS:
        live = paths.config_dir.joinpath(*rel_parts)
        if live.is_file():
            _copy_file(live, paths.backup_dir.joinpath(*rel_parts))
    for _, rel_parts in _DIR_TARGETS:
        live_dir = paths.config_dir.joinpath(*rel_parts)
        if live_dir.is_dir():
            _sync_dir(live_dir, paths.backup_dir.joinpath(*rel_parts))
    for extra in (
        paths.current_wallpaper_file,
        paths.current_rice_file,
        paths.starship_enabled_file,
        paths.i3_post_file,
        paths.xresources_theme_file,
        paths.shell_env_file,
    ):
        if extra.is_file():
            _copy_file(extra, paths.backup_dir / "i3" / extra.name)
    if paths.starship_config_file.is_file():
        _copy_file(paths.starship_config_file, paths.backup_dir / "starship.toml")
    if paths.managed_state_file.is_file():
        _copy_file(paths.managed_state_file, paths.backup_dir / "managed-state.json")

    state = _load_managed_state(paths)
    prev_keys = set(state.get("overlays", {}).keys())
    for key in prev_keys | (extra_keys or set()):
        target = _overlay_target_from_key(key, paths)
        if target is None:
            continue
        bak = paths.backup_dir / "overlays" / key
        if target.is_dir():
            _sync_dir(target, bak)
        elif target.is_file():
            _copy_file(target, bak)


def _restore_live_configs(paths: AppPaths, touched_keys: set[str] | None = None) -> None:
    if not paths.backup_dir.is_dir():
        return
    for _, rel_parts in _FILE_TARGETS:
        bak = paths.backup_dir.joinpath(*rel_parts)
        if bak.is_file():
            _copy_file(bak, paths.config_dir.joinpath(*rel_parts))
    for _, rel_parts in _DIR_TARGETS:
        bak_dir = paths.backup_dir.joinpath(*rel_parts)
        live_dir = paths.config_dir.joinpath(*rel_parts)
        if bak_dir.is_dir():
            _sync_dir(bak_dir, live_dir)
        elif rel_parts in _RESETTABLE_DIR_TARGETS:
            _remove_path(live_dir)
    for extra_name, target in (
        ("current-wallpaper", paths.current_wallpaper_file),
        ("current-rice", paths.current_rice_file),
        ("starship-enabled", paths.starship_enabled_file),
        ("theme-post.conf", paths.i3_post_file),
        ("theme.Xresources", paths.xresources_theme_file),
        ("rice-shell.sh", paths.shell_env_file),
    ):
        bak_extra = paths.backup_dir / "i3" / extra_name
        if bak_extra.is_file():
            _copy_file(bak_extra, target)
        elif extra_name in ("starship-enabled", "theme-post.conf", "theme.Xresources", "rice-shell.sh"):
            target.unlink(missing_ok=True)
    bak_starship = paths.backup_dir / "starship.toml"
    if bak_starship.is_file():
        _copy_file(bak_starship, paths.starship_config_file)

    bak_state = paths.backup_dir / "managed-state.json"
    if bak_state.is_file():
        _copy_file(bak_state, paths.managed_state_file)
    else:
        paths.managed_state_file.unlink(missing_ok=True)

    restored_state = _load_managed_state(paths)
    keys = set(restored_state.get("overlays", {}).keys()) | (touched_keys or set())
    for key in keys:
        target = _overlay_target_from_key(key, paths)
        if target is None:
            continue
        bak = paths.backup_dir / "overlays" / key
        _remove_path(target)
        if bak.is_dir():
            _sync_dir(bak, target)
        elif bak.is_file():
            _copy_file(bak, target)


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

    for candidate in rice.path.rglob("*"):
        if not candidate.is_file() or candidate.suffix not in _PORTABILITY_SUFFIXES:
            continue
        content = candidate.read_text(encoding="utf-8", errors="ignore")
        if "/home/" in content:
            result.warnings.append(
                f"{candidate.relative_to(rice.path)} contains a hardcoded '/home/' path; prefer '~/'."
            )

    py_files = list(rice.path.rglob("*.py"))
    if py_files:
        result.checks_run.append("python")
        for py in py_files:
            try:
                ast.parse(py.read_text(encoding="utf-8"), filename=str(py))
            except SyntaxError as exc:
                result.errors.append(
                    f"Python syntax error in {py.relative_to(rice.path)}:{exc.lineno}: {exc.msg}"
                )

    if not check_live_tools:
        return result

    core_conf = resolved.i3_dir / "core.conf"
    post_conf = rice.path / "i3-post.conf"
    if shutil.which("i3") and theme_file.is_file():
        with tempfile.NamedTemporaryFile("w", suffix=".conf", delete=False) as tmp:
            tmp.write(f"include {theme_file}\n")
            if core_conf.is_file():
                tmp.write(f"include {core_conf}\n")
            if post_conf.is_file():
                tmp.write(f"include {post_conf}\n")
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


def _stop_previous_lifecycle(prev_state: dict, new_rice: Rice, env: dict[str, str]) -> None:
    prev_stop_hook = prev_state.get("stop_hook")
    if prev_stop_hook:
        hook_path = Path(prev_stop_hook)
        if hook_path.is_file():
            subprocess.run(["bash", str(hook_path)], env=env, check=False, timeout=8)

    for proc_name in prev_state.get("stop_processes", []):
        if proc_name:
            subprocess.run(["pkill", "-x", proc_name], env=env, check=False)

    for pattern in prev_state.get("stop_patterns", []):
        if pattern:
            subprocess.run(["pkill", "-f", pattern], env=env, check=False)

    if not new_rice.has_polybar:
        subprocess.run(["pkill", "-x", "polybar"], env=env, check=False)


def _reload_session(
    rice: Rice,
    paths: AppPaths,
    prev_state: dict,
    fonts_changed: bool,
    log_cb: LogCallback | None,
) -> tuple[bool, str]:
    env = runtime_env()
    if log_cb:
        log_cb("Stopping previous rice daemons and reloading desktop environment...")

    _stop_previous_lifecycle(prev_state, rice, env)

    if fonts_changed and shutil.which("fc-cache"):
        subprocess.run(["fc-cache", "-f"], env=env, capture_output=True, check=False)

    if shutil.which("xrdb"):
        xres_core = paths.i3_dir / "Xresources"
        if xres_core.is_file():
            subprocess.run(["xrdb", "-merge", str(xres_core)], env=env, check=False)
        if paths.xresources_theme_file.is_file():
            subprocess.run(["xrdb", "-merge", str(paths.xresources_theme_file)], env=env, check=False)

    if shutil.which("xsetroot"):
        subprocess.run(["xsetroot", "-cursor_name", "left_ptr"], env=env, check=False)

    if shutil.which("xsettingsd") and (paths.i3_dir / "xsettingsd.conf").is_file():
        subprocess.run(["pkill", "-x", "xsettingsd"], env=env, check=False)
        subprocess.Popen(
            ["xsettingsd", "-c", str(paths.i3_dir / "xsettingsd.conf")],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )

    if shutil.which("dunst"):
        subprocess.run(["pkill", "-x", "dunst"], env=env, check=False)
        subprocess.Popen(
            ["dunst"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )

    if shutil.which("i3-msg"):
        # Clear any per-workspace gap overrides left by the previous rice before restarting
        for side in ("inner", "outer", "top", "bottom", "left", "right"):
            subprocess.run(
                ["i3-msg", f"gaps {side} all set 0"],
                env=env,
                capture_output=True,
                check=False,
            )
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

    start_hook = rice.path / "hooks" / "start.sh"
    if start_hook.is_file():
        subprocess.run(["bash", str(start_hook)], env=env, check=False, timeout=12)

    return True, ""


def apply_rice(
    rice: Rice,
    paths: AppPaths | None = None,
    log_cb: LogCallback | None = None,
    reload_session: bool = True,
    install_deps: bool = True,
) -> tuple[bool, str]:
    """Install missing dependencies if needed, sync full rice layers safely, and reload i3."""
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
    prev_state = _load_managed_state(resolved)
    prev_overlays: dict[str, bool] = dict(prev_state.get("overlays", {}))
    desired_overlays = _discover_overlays(rice, resolved)
    all_overlay_keys = set(prev_overlays.keys()) | set(desired_overlays.keys())

    _backup_live_configs(resolved, extra_keys=all_overlay_keys)

    try:
        for src_rel, dst_parts in _FILE_TARGETS:
            _copy_file(rice.path / src_rel, resolved.config_dir.joinpath(*dst_parts))

        post_src = rice.path / "i3-post.conf"
        if post_src.is_file():
            _copy_file(post_src, resolved.i3_post_file)
        else:
            resolved.i3_post_file.write_text("# No post-core overrides for this rice\n", encoding="utf-8")

        xres_src = rice.path / "Xresources"
        if xres_src.is_file():
            _copy_file(xres_src, resolved.xresources_theme_file)
        else:
            resolved.xresources_theme_file.write_text(
                "! Default cursor reset\nXcursor.theme: breeze_cursors\nXcursor.size: 36\n",
                encoding="utf-8",
            )

        shell_src = _resolve_shell_env(rice.path)
        if shell_src is not None:
            _copy_file(shell_src, resolved.shell_env_file)
        else:
            resolved.shell_env_file.write_text("# No custom shell overrides for this rice\n", encoding="utf-8")

        for src_dir, dst_parts in _DIR_TARGETS:
            src_path = rice.path / src_dir
            dst_path = resolved.config_dir.joinpath(*dst_parts)
            if src_path.is_dir():
                _sync_dir(src_path, dst_path)
            elif dst_parts in _RESETTABLE_DIR_TARGETS:
                _remove_path(dst_path)

        # Remove/restore overlays no longer provided by the target rice
        for old_key, had_base in prev_overlays.items():
            if old_key not in desired_overlays:
                target = _overlay_target_from_key(old_key, resolved)
                if target is not None:
                    _restore_base_overlay(old_key, target, had_base, resolved)

        # Apply desired overlays, snapshotting any unmanaged pre-existing user files first
        new_overlays_state: dict[str, bool] = {}
        for key, (src, dst) in desired_overlays.items():
            if key in prev_overlays:
                had_base = prev_overlays[key]
            else:
                had_base = _snapshot_base_overlay(key, dst, resolved)
            if src.is_dir():
                _sync_dir(src, dst)
            elif src.is_file():
                _copy_file(src, dst)
            new_overlays_state[key] = had_base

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

        stop_hook = rice.path / "hooks" / "stop.sh"
        _save_managed_state(
            resolved,
            {
                "rice_id": rice.rice_id,
                "overlays": new_overlays_state,
                "stop_hook": str(stop_hook) if stop_hook.is_file() else "",
                "stop_processes": rice.stop_processes,
                "stop_patterns": rice.stop_patterns,
            },
        )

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
        _restore_live_configs(resolved, touched_keys=all_overlay_keys)
        return False, str(exc)

    prev_font_keys = {k for k in prev_overlays if k.startswith("fonts/")}
    new_font_keys = {k for k in desired_overlays if k.startswith("fonts/")}
    fonts_changed = prev_font_keys != new_font_keys

    if reload_session:
        ok, err = _reload_session(rice, resolved, prev_state, fonts_changed, log_cb)
        if not ok:
            return False, err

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
        for bundle_dir, live_parts in _DIR_TARGETS:
            live_path = resolved.config_dir.joinpath(*live_parts)
            if live_path.is_dir():
                _sync_dir(live_path, dest / bundle_dir)

        for opt_dir in ("gtk-3.0", "gtk-4.0", "conky", "cava"):
            live_opt = resolved.config_dir / opt_dir
            if live_opt.is_dir():
                _sync_dir(live_opt, dest / opt_dir)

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

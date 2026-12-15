"""Command-line interface for i3 Rice Switcher."""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .config import AppPaths
from .gui import launch_gui
from .rofi_picker import run_rofi_picker
from .switcher import apply_rice, create_rice_bundle, load_rices, validate_rice


def _find_rice(rice_id: str, paths: AppPaths):
    rices = {r.rice_id: r for r in load_rices(paths)}
    return rices.get(rice_id), rices


def _cmd_list(paths: AppPaths) -> int:
    rices = load_rices(paths)
    if not rices:
        print(f"No rices found in {paths.rices_dir}")
        return 1
    for rice in rices:
        marker = "*" if rice.is_active else " "
        missing = f"missing: {', '.join(rice.all_missing)}" if rice.all_missing else "ready"
        print(f" {marker} {rice.rice_id:<18} | {rice.name:<18} | {missing:<28} | {rice.tagline}")
    return 0


def _cmd_info(rice_id: str, paths: AppPaths) -> int:
    rice, available = _find_rice(rice_id, paths)
    if not rice:
        print(f"Unknown rice '{rice_id}'. Available: {', '.join(available)}", file=sys.stderr)
        return 1
    print(f"ID:        {rice.rice_id}")
    print(f"Name:      {rice.name}")
    print(f"Active:    {'yes' if rice.is_active else 'no'}")
    print(f"Tagline:   {rice.tagline}")
    print(f"Style:     {rice.style}")
    print(f"Path:      {rice.path}")
    print(f"Preview:   {rice.preview_path or 'none'}")
    print(f"Wallpaper: {rice.wallpaper_path or 'none'}")
    print(f"Colors:    {', '.join(rice.colors) or 'none'}")
    print(f"Pacman:    {', '.join(rice.pacman_pkgs) or 'none'}")
    print(f"AUR:       {', '.join(rice.aur_pkgs) or 'none'}")
    print(f"Missing:   {', '.join(rice.all_missing) or 'none (ready)'}")
    return 0


def _cmd_apply(rice_id: str, paths: AppPaths, no_reload: bool) -> int:
    rice, available = _find_rice(rice_id, paths)
    if not rice:
        print(f"Unknown rice '{rice_id}'. Available: {', '.join(available)}", file=sys.stderr)
        return 1
    ok, err = apply_rice(rice, paths=paths, log_cb=print, reload_session=not no_reload)
    if not ok:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    return 0


def _cmd_validate(rice_id: str | None, paths: AppPaths) -> int:
    rices = load_rices(paths)
    if not rices:
        print(f"No rices found in {paths.rices_dir}", file=sys.stderr)
        return 1
    targets = [r for r in rices if rice_id is None or r.rice_id == rice_id]
    if not targets:
        print(f"Unknown rice '{rice_id}'", file=sys.stderr)
        return 1

    had_error = False
    for rice in targets:
        res = validate_rice(rice, paths=paths)
        status = "OK" if res.ok else "FAIL"
        checks = ", ".join(res.checks_run) or "manifest"
        print(f"[{status}] {rice.rice_id} ({checks})")
        for warn in res.warnings:
            print(f"  WARN: {warn}")
        for err in res.errors:
            print(f"  ERR:  {err}")
        if not res.ok:
            had_error = True
    return 1 if had_error else 0


def _cmd_new(
    rice_id: str,
    name: str | None,
    tagline: str,
    from_current: bool,
    paths: AppPaths,
) -> int:
    try:
        dest = create_rice_bundle(
            rice_id=rice_id,
            name=name,
            tagline=tagline,
            from_current=from_current,
            paths=paths,
        )
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Created rice bundle at {dest}")
    print(f"Validate it with: i3-rice-switcher validate {rice_id}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="i3-rice-switcher",
        description="Visual GTK3 & Rofi theme switcher for i3wm with automatic dependency install.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--rofi", action="store_true", help="Launch compact Rofi thumbnail picker")

    sub = parser.add_subparsers(dest="command")
    sub.add_parser("list", help="List available rices and package readiness")

    info_p = sub.add_parser("info", help="Show detailed metadata for a rice")
    info_p.add_argument("rice_id", help="Rice ID")

    apply_p = sub.add_parser("apply", help="Install missing packages and apply a rice")
    apply_p.add_argument("rice_id", help="Rice ID")
    apply_p.add_argument("--no-reload", action="store_true", help="Sync files without restarting i3/dunst")

    val_p = sub.add_parser("validate", help="Validate one or all rice bundles")
    val_p.add_argument("rice_id", nargs="?", help="Optional rice ID (defaults to all)")

    new_p = sub.add_parser("new", help="Create a new rice skeleton or snapshot current setup")
    new_p.add_argument("rice_id", help="New rice ID (lowercase letters, digits, '-' or '_')")
    new_p.add_argument("--name", help="Human-friendly display name")
    new_p.add_argument("--tagline", default="Custom i3wm rice theme", help="Short theme description")
    new_p.add_argument(
        "--from-current",
        action="store_true",
        help="Snapshot your current active ~/.config setup into the new bundle",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    paths = AppPaths.from_env()

    if args.command == "list":
        return _cmd_list(paths)
    if args.command == "info":
        return _cmd_info(args.rice_id, paths)
    if args.command == "apply":
        return _cmd_apply(args.rice_id, paths, no_reload=args.no_reload)
    if args.command == "validate":
        return _cmd_validate(args.rice_id, paths)
    if args.command == "new":
        return _cmd_new(args.rice_id, args.name, args.tagline, args.from_current, paths)
    if args.rofi:
        return run_rofi_picker(paths)
    return launch_gui(paths)

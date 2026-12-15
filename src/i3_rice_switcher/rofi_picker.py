"""Rofi thumbnail quick-switcher for i3 Rice Switcher (--rofi)."""

from __future__ import annotations

import subprocess

from .config import AppPaths, runtime_env
from .switcher import apply_rice, load_rices, notify


def run_rofi_picker(paths: AppPaths | None = None) -> int:
    """Display an icon-enabled Rofi menu of all rices and apply the user's choice."""
    resolved = paths or AppPaths.from_env()
    rices = load_rices(resolved)
    if not rices:
        notify("i3 Rice Switcher", f"No rices found in {resolved.rices_dir}", urgency="critical")
        return 1

    entries: list[str] = []
    for rice in rices:
        tags: list[str] = []
        if rice.is_active:
            tags.append("ACTIVE")
        if rice.all_missing:
            tags.append(f"+install: {', '.join(rice.all_missing)}")
        else:
            tags.append("ready")

        label = f"{rice.name}  [{', '.join(tags)}] — {rice.tagline}"
        if rice.preview_path:
            entries.append(f"{label}\0icon\x1f{rice.preview_path}")
        else:
            entries.append(label)

    theme_override = (
        "window { width: 1080px; } "
        "listview { lines: 6; spacing: 10px; } "
        "element { padding: 10px 14px; spacing: 16px; } "
        "element-icon { size: 120px; border-radius: 8px; }"
    )
    proc = subprocess.run(
        [
            "rofi",
            "-dmenu",
            "-i",
            "-show-icons",
            "-format",
            "i",
            "-p",
            "Rice",
            "-theme-str",
            theme_override,
        ],
        input="\n".join(entries),
        capture_output=True,
        text=True,
        env=runtime_env(),
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return 0

    chosen = rices[int(proc.stdout.strip())]
    if chosen.all_missing:
        notify(
            f"Installing packages for {chosen.name}",
            f"Missing: {', '.join(chosen.all_missing)}",
        )
    ok, err = apply_rice(chosen, paths=resolved)
    if not ok:
        notify(f"Failed to switch to {chosen.name}", err, urgency="critical")
        return 1
    return 0

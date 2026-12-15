"""Package inspection and installation helpers (pacman + AUR)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from typing import Callable

from .config import runtime_env
from .models import Rice

LogCallback = Callable[[str], None]


def get_installed_packages() -> set[str]:
    """Return the set of installed pacman/AUR package names on the system."""
    if not shutil.which("pacman"):
        return set()
    res = subprocess.run(
        ["pacman", "-Qq"],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        return set()
    return {line.strip() for line in res.stdout.splitlines() if line.strip()}


def find_aur_helper() -> str | None:
    """Return the first available AUR helper binary (`yay` or `paru`)."""
    for helper in ("yay", "paru"):
        if shutil.which(helper):
            return helper
    return None


def find_terminal_runner() -> list[str] | None:
    """Return `[terminal, exec_flag]` for launching interactive AUR installs."""
    for term, flag in (("alacritty", "-e"), ("kitty", "-e"), ("xterm", "-e")):
        if shutil.which(term):
            return [term, flag]
    return None


def _run_streaming(cmd: list[str], log_cb: LogCallback | None) -> tuple[bool, str]:
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=runtime_env(),
    )
    lines: list[str] = []
    assert proc.stdout is not None
    for raw in proc.stdout:
        line = raw.rstrip()
        if line:
            lines.append(line)
            if log_cb:
                log_cb(line)
    rc = proc.wait()
    if rc != 0:
        tail = "\n".join(lines[-8:]) if lines else f"Command exited with code {rc}"
        return False, tail
    return True, ""


def _pacman_prefix() -> list[str] | None:
    if os.geteuid() == 0:
        return []
    if sys.stdin.isatty() and shutil.which("sudo"):
        return ["sudo"]
    if shutil.which("pkexec"):
        return ["pkexec"]
    if shutil.which("sudo"):
        return ["sudo"]
    return None


def install_missing_packages(rice: Rice, log_cb: LogCallback | None = None) -> tuple[bool, str]:
    """Install any missing pacman and AUR dependencies for `rice` before applying."""
    installed = get_installed_packages()
    missing_pacman = [p for p in rice.pacman_pkgs if p not in installed]
    missing_aur = [p for p in rice.aur_pkgs if p not in installed]

    if missing_pacman:
        prefix = _pacman_prefix()
        if prefix is None:
            return (
                False,
                "Neither pkexec nor sudo is available to install pacman packages: "
                + ", ".join(missing_pacman),
            )
        if log_cb:
            log_cb(f"Installing pacman packages: {', '.join(missing_pacman)}")
        ok, err = _run_streaming(
            [*prefix, "pacman", "-S", "--needed", "--noconfirm", *missing_pacman],
            log_cb,
        )
        if not ok:
            return False, f"Pacman installation failed or was cancelled:\n{err}"

    if missing_aur:
        helper = find_aur_helper()
        if not helper:
            return (
                False,
                f"No AUR helper ('yay' or 'paru') found for packages: {', '.join(missing_aur)}",
            )
        if log_cb:
            log_cb(f"Installing AUR packages via {helper}: {', '.join(missing_aur)}")
        if sys.stdin.isatty():
            cmd = [helper, "-S", "--needed", "--noconfirm", *missing_aur]
        else:
            term = find_terminal_runner()
            if not term:
                return False, f"No terminal found to run {helper} for: {', '.join(missing_aur)}"
            cmd = [*term, helper, "-S", "--needed", "--noconfirm", *missing_aur]
        ok, err = _run_streaming(cmd, log_cb)
        if not ok:
            return False, f"AUR installation failed:\n{err}"

    if missing_pacman or missing_aur:
        after = get_installed_packages()
        still_missing = [p for p in rice.all_packages if p not in after]
        if still_missing:
            return (
                False,
                "Packages still missing after installation attempt: " + ", ".join(still_missing),
            )

    return True, ""

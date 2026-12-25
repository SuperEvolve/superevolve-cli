"""Keeps se itself up to date with nobody asking: `se update`, run in the background.

After a command, and every few minutes in the process of `se agent connect`, se starts `se update` in
a process of its own, at most once in six hours for a home directory. That command asks the platform
which se it runs and leaves at once unless that one is newer; otherwise it installs it the way this se
was installed and has it take over the background process. Nobody waits for it and what it says goes to
the file that marks the attempt (`~/.config/superevolve/updates/<six hours>.log`).

Only an se that is a program of its own is updated: the binary release, uv tool and pipx. One that pip
put into an environment, or a checkout, belongs to that project. Nor is it done in a member sandbox, in
a hosted conversation or in CI. `se update --auto off` or SE_AUTO_UPDATE=0 stops it."""

from __future__ import annotations

import contextlib
import os
import subprocess
import sys
import time
from collections.abc import Mapping
from pathlib import Path

from . import install
from .config import CONFIG_FILE, read_config
from .errors import CliError

DIRECTORY = Path(".config") / "superevolve" / "updates"
EVERY_SECONDS = 6 * 60 * 60
# How often the background process of `se agent connect` tries: the mark of an attempt decides.
LOOK_SECONDS = 600.0
_OFF = {"0", "false", "no", "off"}


def switched_off(home: Path, environ: Mapping[str, str]) -> str | None:
    """What the person turned it off with (the variable, or `config`), or None while it is on."""
    if environ.get("SE_AUTO_UPDATE", "").strip().lower() in _OFF:
        return "SE_AUTO_UPDATE"
    return "config" if read_config(home / CONFIG_FILE).get("auto_update") is False else None


def allowed(home: Path, environ: Mapping[str, str]) -> bool:
    if install.in_sandbox() or environ.get("SE_SESSION_ID") or environ.get("CI"):
        return False
    try:
        return switched_off(home, environ) is None and install.where().manner != "pip"
    except CliError:  # an install this user cannot write to, or a config se cannot read
        return False


def _command() -> list[str]:
    return [sys.executable, *([] if getattr(sys, "frozen", False) else ["-I", "-m", "superevolve"]), "update", "--json"]


def start(home: Path, environ: Mapping[str, str]) -> bool:
    """Starts `se update` in the background unless one was started within the same six hours; whether
    it did. Creating the file is what claims the attempt, so of several se at once only one does, and
    where it cannot be created (an agent's sandbox) nothing is started."""
    if not allowed(home, environ):
        return False
    mark = home / DIRECTORY / f"{int(time.time() // EVERY_SECONDS)}.log"
    if mark.exists():
        return False
    try:
        mark.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        said = os.open(mark, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except OSError:
        return False
    with os.fdopen(said, "wb") as log:
        for old in mark.parent.glob("*.log"):
            if old != mark:
                with contextlib.suppress(OSError):
                    old.unlink()
        try:
            process = subprocess.Popen(_command(), env=dict(environ), stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True,
                                       creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0, cwd=home)
        except OSError:
            return False
    process.returncode = 0  # left to itself: Python would otherwise warn that it still runs
    return True

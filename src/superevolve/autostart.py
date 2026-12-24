"""Starting the process of `se agent connect` again when the person signs in to the computer, so its
agents come back online after a restart without anyone running `se agent connect` again.

What starts at sign-in is `python -I -m superevolve.presence --resume <directory>`: it reads what to
report from launch.json in that directory and the key from the config file `se login` wrote, so the
key is in no command line, no environment and no file of its own. Each system's own place for a
program the user starts at sign-in, in the user's home, with nothing to approve:

- macOS: a launch agent, ~/Library/LaunchAgents/ai.superevolve.agent-connect.plist, RunAtLoad.
- Linux: a systemd user unit, ~/.config/systemd/user/superevolve-agent-connect.service, wanted by
  default.target (the link `systemctl --user enable` would make, made directly).
- Windows: a command in the Startup folder of the user's Start menu.

`se agent disconnect` takes the entry away again."""

from __future__ import annotations

import os
import plistlib
import shlex
import sys
from collections.abc import Mapping
from pathlib import Path

from .workers import worker_command

LABEL = "ai.superevolve.agent-connect"
UNIT = "superevolve-agent-connect.service"
WINDOWS_FILE = "superevolve-agent-connect.cmd"


def _command(python: str, root: Path) -> list[str]:
    return [*worker_command("presence", python), "--resume", str(root)]


def entry(home: Path, system: str | None = None) -> Path:
    """Where this system keeps the entry, in `home`."""
    system = system or sys.platform
    if system == "darwin":
        return home / "Library/LaunchAgents" / f"{LABEL}.plist"
    if system.startswith("win"):
        return home / "AppData/Roaming/Microsoft/Windows/Start Menu/Programs/Startup" / WINDOWS_FILE
    return home / ".config/systemd/user" / UNIT


def _wants(home: Path) -> Path:
    return home / ".config/systemd/user/default.target.wants" / UNIT


def install(home: Path, root: Path, environment: Mapping[str, str], python: str | None = None, system: str | None = None) -> Path:
    """Writes the entry that starts the process at sign-in; `environment` is what it runs with (the
    PATH and proxies `se agent connect` found, never a key)."""
    system = system or sys.platform
    python = python or sys.executable
    path = entry(home, system)
    path.parent.mkdir(parents=True, exist_ok=True)
    command = _command(python, root)
    if system == "darwin":
        content = plistlib.dumps({
            "Label": LABEL, "ProgramArguments": command, "RunAtLoad": True, "ProcessType": "Background",
            "EnvironmentVariables": dict(environment), "WorkingDirectory": str(root),
            "StandardOutPath": os.devnull, "StandardErrorPath": os.devnull,
        })
        path.write_bytes(content)
    elif system.startswith("win"):
        pythonw = Path(python).with_name("pythonw.exe")
        runner = str(pythonw) if not getattr(sys, "frozen", False) and pythonw.exists() else python
        quoted = " ".join(f'"{part}"' for part in [runner, *command[1:]])
        path.write_text(f'@echo off\r\nstart "" /b {quoted}\r\n', encoding="utf-8")
    else:
        lines = ["[Unit]", "Description=SuperEvolve: keep this computer's agents online", "", "[Service]",
                 f"ExecStart={shlex.join(command)}", f"WorkingDirectory={root}", "Restart=on-failure", "RestartSec=30",
                 "KillMode=process"]  # The update it starts replaces it, and must outlive it.
        lines += [f'Environment="{key}={value}"' for key, value in environment.items() if '"' not in value and "\n" not in value]
        lines += ["", "[Install]", "WantedBy=default.target", ""]
        path.write_text("\n".join(lines), encoding="utf-8")
        wants = _wants(home)
        wants.parent.mkdir(parents=True, exist_ok=True)
        wants.unlink(missing_ok=True)
        wants.symlink_to(path)
    return path


def remove(home: Path, system: str | None = None) -> bool:
    """Takes the entry away; whether there was one."""
    system = system or sys.platform
    path = entry(home, system)
    existed = path.exists()
    path.unlink(missing_ok=True)
    if not system.startswith(("darwin", "win")):
        _wants(home).unlink(missing_ok=True)
    return existed


def installed(home: Path, system: str | None = None) -> bool:
    return entry(home, system).exists()

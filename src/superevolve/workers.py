"""Launch only the four private workers, from either a Python install or a bundled executable."""
from __future__ import annotations

import sys
from typing import Literal


def worker_command(name: Literal["presence", "bridge", "telemetry", "panel"], executable: str | None = None) -> list[str]:
    program = executable or sys.executable
    if getattr(sys, "frozen", False):
        return [program, f"--se-worker-{name}"]
    return [program, "-I", "-m", f"superevolve.{name}"]


def check_pid(pid: int) -> None:
    """Raise ProcessLookupError for a dead worker. Signal zero is unsafe on Windows."""
    if pid <= 0:
        raise ProcessLookupError(pid)
    if sys.platform != "win32":
        import os
        os.kill(pid, 0)
        return
    import _winapi

    try:
        handle = _winapi.OpenProcess(_winapi.SYNCHRONIZE, False, pid)
    except OSError as error:
        if error.winerror == 87:  # ERROR_INVALID_PARAMETER for a PID that no longer exists
            raise ProcessLookupError(pid) from error
        raise
    try:
        if _winapi.WaitForSingleObject(handle, 0) != _winapi.WAIT_TIMEOUT:
            raise ProcessLookupError(pid)
    finally:
        _winapi.CloseHandle(handle)

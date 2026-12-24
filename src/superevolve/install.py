"""Where this se is installed, and what would install another se over it.

How se was installed is read from where this file sits: a uv tool's venv (`/uv/tools/`), a pipx
venv (`/pipx/venvs/`), else whatever `pip` of the running interpreter put there; the binary release
(plugin.py) is a program of its own, and says so. A member sandbox's copy comes from the image
(`/opt/superevolve/`) or from the plugin the platform chose for the turn, and is never touched: the
platform hands out a sandbox with the se it runs and replaces it when that changes.

What se installs always comes from `SOURCE`, se's own repository: the platform says which commit to
install and nothing else, so no answer can point se at another repository. The commit itself still
decides the code — GitHub serves any commit in this repository's fork network by its id, a fork's
included — so se is as trustworthy as the platform it asks and the https address it asks over.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import superevolve

from . import plugin
from .errors import REFUSED, USAGE, CliError
from .i18n import _

SOURCE = "SuperEvolve/superevolve-cli"
# What an installer's own venv has in its path, and where a member sandbox's se comes from.
UV_TOOL = "/uv/tools/"
PIPX = "/pipx/venvs/"
SANDBOX = ("/opt/superevolve/", "/var/cache/superevolve/", "/mnt/se-plugins/")


@dataclass(frozen=True)
class Install:
    """How this se is installed (`binary`, `uv-tool`, `pipx` or `pip`) and the directory it is installed in."""

    manner: str
    path: Path


def installed_at() -> Path:
    """The directory this se is installed in: the one this very package is loaded from."""
    return Path(superevolve.__file__).resolve().parent


def in_sandbox() -> bool:
    """Whether this se is a member sandbox's own copy, which the platform gives and replaces."""
    return installed_at().as_posix().startswith(SANDBOX)


def where() -> Install:
    """How se was installed, read from the directory it is installed in. A sandbox's copy and an
    install this user cannot write to are refused here, before anything is installed."""
    path = installed_at()
    if in_sandbox():
        raise CliError("update_in_sandbox", _(
            "this se is the member sandbox's own copy, from {path}: a sandbox is not updated from inside. The platform gives you a sandbox with the se it "
            "runs and replaces it when that se changes; update the se on your own computer instead").format(path=path), REFUSED)
    if (root := plugin.root()) is not None:
        return Install("binary", root)
    # What an installer writes is the directory se's package sits in (site-packages): pip replaces
    # the package there, and uv and pipx rewrite the venv that holds it.
    if not os.access(path.parent, os.W_OK):
        raise CliError("update_unwritable", _(
            "se is installed in {path}, which this user cannot write to: run se update as the user who installed it").format(path=path.parent), USAGE)
    text = path.as_posix()
    return Install("uv-tool" if UV_TOOL in text else "pipx" if PIPX in text else "pip", path)


def installer(install: Install, spec: str, environ: Mapping[str, str]) -> list[str]:
    """What installs `spec` over this se: the tool that put it there, else pip of this interpreter."""
    if install.manner == "pip":
        if importlib.util.find_spec("pip") is None:
            raise CliError("installer_missing", _(
                "se was installed with pip, but {python} has no pip to install with: install pip there, or install se with uv tool or pipx").format(
                python=sys.executable), USAGE)
        return [sys.executable, "-m", "pip", "install", "--upgrade", spec]
    name = "uv" if install.manner == "uv-tool" else "pipx"
    tool = shutil.which(name, path=environ.get("PATH"))
    if tool is None:
        raise CliError("installer_missing", _(
            "se was installed with {tool}, which is not on PATH: put it back on PATH and run se update again").format(tool=name), USAGE)
    # Both take the requirement itself, and --force puts this se's commands back whatever is there.
    return [tool, "tool", "install", "--force", spec] if install.manner == "uv-tool" else [tool, "install", "--force", spec]

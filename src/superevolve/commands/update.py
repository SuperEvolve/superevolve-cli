"""se update: install the se the platform runs.

`GET /v1/cli` says which version of se the platform runs and the commit it was built at — the same
se a member sandbox holds (versions.py asks, and the daily check uses the same answer). se installs
that commit of its own repository, so what runs here and what runs in a sandbox are one build, and
an answer can only choose a commit of that repository, never a source of its own. No key is sent:
someone whose key no longer works is the one who most needs to upgrade.

The binary release is replaced by the same version's release, checked against its SHA-256
(plugin.py): the new program puts itself into the agents that have se and takes over the background
process of `se agent connect`. For every other se, install.py says how it was installed and what installs another over it. The exit codes follow
errors.py: running se update in a sandbox is a refusal of the request itself (exit 4); a setup on
this computer that is in the way — an install this user cannot write to, a missing installer, an se
that is not on PATH or not the one just installed — is exit 2; a platform that cannot say which se
it runs and an installer that failed are exit 5, and may work later.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .. import __version__, autostart, autoupdate, install, plugin
from ..config import CONFIG_FILE, read_config, write_config
from ..context import Context
from ..errors import UNAVAILABLE, USAGE, CliError
from ..i18n import _
from ..output import Result
from ..presence import LAUNCH
from ..versions import Published, newer, platform_se
from . import agent_connect
from .setup import agent_lines


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    update = subcommands.add_parser("update", parents=[common], help=_("update se to the version the platform runs"), description=_(
        "The platform says which version of se it runs and the commit it was built at: the se its member sandboxes hold. se installs that commit of its own "
        "repository the way this se was installed (the binary release, uv tool, pipx, or pip), then checks that the se on your PATH says the new version. It asks the platform se already "
        "uses (from se login, or SE_API) and sends no API key, so a key that stopped working is no reason to be turned away."))
    update.add_argument("--auto", choices=("on", "off"), help=_("whether se updates itself in the background (it does unless turned off); changes only that, and installs nothing now"))
    update.set_defaults(handler=update_command)


def _auto(context: Context, on: bool) -> Result:
    path = context.home / CONFIG_FILE
    kept = {name: value for name, value in read_config(path).items() if name != "auto_update"}
    write_config(path, kept if on else {**kept, "auto_update": False})
    by = autoupdate.switched_off(context.home, context.environ)
    line = (_("se updates itself in the background") if by is None else _("se updates only when you run se update") if by == "config"
            else _("se updates only when you run se update: {variable} turns the rest off").format(variable=by))
    return Result(data={"auto": by is None, **({"disabled_by": by} if by else {})}, lines=[line], brief="on" if by is None else "off")


async def _platform(context: Context) -> Published:
    """What the platform says it runs, asked with no key: whoever cannot sign in needs this most."""
    async with context.client(signed=False) as client:
        return await platform_se(client)


def _on_path(context: Context) -> tuple[Path, str]:
    """Where the `se` the next command runs is, and the version it says it is."""
    found = shutil.which("se", path=context.environ.get("PATH"))
    if found is None:
        raise CliError("se_not_on_path", _("se is not on PATH, so se update cannot check which se your next command would run"), USAGE)
    ran = context.runner([found, "--version"])
    if ran.returncode != 0:
        raise CliError("update_unverified", _("{path} --version exited with {code}: {output}").format(
            path=found, code=ran.returncode, output=(ran.stderr or ran.stdout).strip()), USAGE)
    return Path(found), ran.stdout.strip().removeprefix("se ").strip()


def _ran(context: Context, command: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        return context.runner(command)
    except OSError as error:
        return subprocess.CompletedProcess(command, 1, "", str(error))


def _reconnect(context: Context, exe: str) -> bool | None:
    """Has the new se take over what keeps this computer's agents online: whether it did, or None
    when they are not connected. The old program would go on running, and start again at sign-in."""
    root = agent_connect.root_of(context)
    status = agent_connect.read_status(root)
    try:
        launch = json.loads((root / LAUNCH).read_text(encoding="utf-8"))
        if status is None or status.get("state") == "stopped" or launch["project"]:
            # The skills of a project are reported from its directory, which only the person knows to be in.
            return False if status and status.get("state") != "stopped" else None
        command = [exe, "agent", "connect", "--name", launch["name"], "--workspace", launch["workspace_id"], "--json"]
    except (OSError, ValueError, KeyError, TypeError):
        return None if status is None or status.get("state") == "stopped" else False
    if not autostart.installed(context.home):
        command.append("--no-autostart")
    return _ran(context, command).returncode == 0


async def _update_binary(context: Context, how: install.Install, wanted: Published, data: dict[str, Any]) -> Result:
    with context.out.download(_("Downloading se {version}…").format(version=wanted.version)) as told:
        root = await plugin.download(wanted.version, install.SOURCE, plugin.base(context.home, context.environ), context.transport, told)
    exe = str(plugin.program(root))
    said = _ran(context, [exe, "--version"])
    running = said.stdout.strip().removeprefix("se ").strip()
    if said.returncode != 0 or running != wanted.version:
        raise CliError("update_unverified", _("{path} --version exited with {code}: {output}").format(
            path=exe, code=said.returncode, output=(said.stderr or said.stdout).strip()), USAGE)
    setup = _ran(context, [exe, "agent", "setup", "--installed", "--json"])
    try:
        placed = json.loads(setup.stdout)
    except ValueError:
        placed = None
    if setup.returncode != 0 or not isinstance(placed, dict):
        raise CliError("update_failed", _("se {version} is in {path}, but it could not be put into your agents: {output}").format(
            version=wanted.version, path=root, output=(setup.stderr or setup.stdout).strip()), UNAVAILABLE, extra={"command": [exe, "agent", "setup"]})
    connected = _reconnect(context, exe)
    return Result(
        data={**data, "updated": True, "install": {"manner": how.manner, "path": str(root), "se": exe}, "agents": placed["agents"], "reconnected": connected},
        lines=[_("✓ Updated se {old} → {new}").format(old=__version__, new=wanted.version), *agent_lines(placed["agents"]),
               *([_("The background process still runs the older se: run se agent connect")] if connected is False else []),
               _("Start a new session in your agents to use its skills.")],
        brief=wanted.version,
    )


async def update_command(context: Context, args: argparse.Namespace) -> Result:
    if args.auto is not None:
        return _auto(context, args.auto == "on")
    wanted = await _platform(context)
    data = {"se": __version__, "platform": {"version": wanted.version, "commit": wanted.commit}, "source": install.SOURCE}
    # Only forward: an se newer than the platform's (installed from main before the platform names it)
    # is not taken back to an older one, which might not even have se update.
    if not newer(wanted.version, __version__):
        said = (_("se {version} is the se the platform runs").format(version=__version__) if wanted.version == __version__
                else _("se {version} is newer than the se the platform runs ({platform}): there is nothing to update to").format(
                    version=__version__, platform=wanted.version))
        return Result(data={**data, "updated": False}, lines=[said], brief=__version__)
    how = install.where()
    if how.manner == "binary":
        return await _update_binary(context, how, wanted, data)
    command = install.installer(how, wanted.spec, context.environ)
    context.out.progress(_("Installing se {version} from {spec}…").format(version=wanted.version, spec=wanted.spec))
    ran = context.runner(command)
    if ran.returncode != 0:
        raise CliError("update_failed", _("{program} exited with {code}: {output}").format(
            program=command[0], code=ran.returncode, output=(ran.stderr or ran.stdout).strip()), UNAVAILABLE, extra={"command": command})
    se, running = _on_path(context)
    if running != wanted.version:
        raise CliError("update_unverified", _("se {version} was installed, but {path} --version says {running}: that se is not the one that was installed").format(
            version=wanted.version, path=se, running=running), USAGE, extra={"expected": wanted.version, "running": running, "se": str(se)})
    connected = _reconnect(context, str(se))
    return Result(
        data={**data, "updated": True, "install": {"manner": how.manner, "path": str(how.path), "command": command, "se": str(se)}, "reconnected": connected},
        lines=[_("✓ Updated se {old} → {new}").format(old=__version__, new=wanted.version), f"  {wanted.spec}",
               *([_("The background process still runs the older se: run se agent connect")] if connected is False else [])],
        brief=wanted.version,
    )

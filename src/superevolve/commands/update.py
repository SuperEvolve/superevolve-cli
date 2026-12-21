"""se update: install the se the platform runs.

`GET /v1/cli` says which version of se the platform runs and the commit it was built at — the same
se a member sandbox holds (versions.py asks, and the daily check uses the same answer). se installs
that commit of its own repository, so what runs here and what runs in a sandbox are one build, and
an answer can only choose a commit of that repository, never a source of its own. No key is sent:
someone whose key no longer works is the one who most needs to upgrade.

install.py says how this se was installed and what installs another over it. The exit codes follow
errors.py: running se update in a sandbox is a refusal of the request itself (exit 4); a setup on
this computer that is in the way — an install this user cannot write to, a missing installer, an se
that is not on PATH or not the one just installed — is exit 2; a platform that cannot say which se
it runs and an installer that failed are exit 5, and may work later.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from .. import __version__, install
from ..context import Context
from ..errors import UNAVAILABLE, USAGE, CliError
from ..i18n import _
from ..output import Result
from ..versions import Published, newer, platform_se


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    update = subcommands.add_parser("update", parents=[common], help=_("update se to the version the platform runs"), description=_(
        "The platform says which version of se it runs and the commit it was built at: the se its member sandboxes hold. se installs that commit of its own "
        "repository the way this se was installed (uv tool, pipx, or pip), then checks that the se on your PATH says the new version. It asks the platform se already "
        "uses (from se login, or SE_API) and sends no API key, so a key that stopped working is no reason to be turned away."))
    update.set_defaults(handler=update_command)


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


async def update_command(context: Context, args: argparse.Namespace) -> Result:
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
    return Result(
        data={**data, "updated": True, "install": {"manner": how.manner, "path": str(how.path), "command": command, "se": str(se)}},
        lines=[_("✓ Updated se {old} → {new}").format(old=__version__, new=wanted.version), f"  {wanted.spec}"],
        brief=wanted.version,
    )

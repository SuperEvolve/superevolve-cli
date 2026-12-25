"""The se the platform runs: asking which it is, and the one line that says this one is older.

`GET /v1/cli` says the version of se the platform runs and the commit it was built at — the same se
its member sandboxes hold. It takes no key, so an se whose key stopped working can still ask, and
it is the platform's own path (`engine="platform"`), as the sign-in routes are.

se is installed from its repository and published to no package index, so that answer is the only
way an installed se learns it is behind. After a command has printed its own result, se asks, at
most once a day, and says one line on stderr when the platform's se is newer. The day is kept in
`~/.config/superevolve/version-note.json` (`{"checked": "<ISO 8601, UTC>", "version": "0.4.0"}`),
beside the config file but never inside it: when the check was last made, and what it saw. A check
that fails is written down too, so a platform that is down is asked once a day and not once a
command. That note is se's own, not the person's config: one se cannot read is written again, and
one se cannot write is said out loud (`version_note_unwritable`) and changes nothing else — the
command the person ran keeps its own result and its own exit code.
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from superevolve_sdk import ApiConnectionError, ApiError, Client, Retry

from . import CLIENT, __version__, autoupdate, install
from .config import Settings, write_config
from .context import Context
from .errors import UNAVAILABLE, CliError, from_failure
from .i18n import _
from .output import Output

NOTE_FILE = Path(".config") / "superevolve" / "version-note.json"
DAY = timedelta(days=1)
# The check is nobody's errand but se's own: one try, and a short wait, so a platform that is slow
# or down costs the person a moment after their command and nothing else.
CHECK_SECONDS = 5.0
# A version se can order, and se's own releases are: numbers and dots, of a length a version has.
# se compares the platform's with its own, so one of another shape is an answer se cannot act on.
VERSION = re.compile(r"[0-9]{1,6}(?:\.[0-9]{1,6}){0,5}")
COMMIT = re.compile(r"[0-9a-f]{40}")


@dataclass(frozen=True)
class Published:
    """The se the platform runs: the version it calls itself, and the commit it was built at."""

    version: str
    commit: str

    @property
    def spec(self) -> str:
        """What to install: se's own repository at that commit, so this se is the sandbox's se exactly."""
        return f"git+https://github.com/{install.SOURCE}@{self.commit}"


def published(answer: object) -> Published:
    """The platform's answer about its se, checked at the boundary: a version se can compare with
    its own, and the full commit se installs. Nothing else in the answer decides anything."""
    if (not isinstance(answer, dict) or not isinstance(answer.get("version"), str) or not VERSION.fullmatch(answer["version"])
            or not isinstance(answer.get("commit"), str) or not COMMIT.fullmatch(answer["commit"])):
        raise CliError("invalid_response", _("the platform's answer about the se it runs is incomplete"), UNAVAILABLE,
                       extra={"fields": ["version", "commit"]})
    return Published(answer["version"], answer["commit"])


async def platform_se(client: Client) -> Published:
    """What the platform says it runs. A platform too old to have the route is told apart from one
    that is not there: its code says se update is newer than it is."""
    try:
        answer = await client.get("/v1/cli", engine="platform")
    except ApiError as error:
        if error.status == 404:
            raise CliError("cli_version_unknown", _(
                "this platform does not say which se it runs (GET /v1/cli answered 404): it is older than se update. Install se again from "
                "git+https://github.com/{source} to get the newest one").format(source=install.SOURCE), UNAVAILABLE) from error
        raise
    return published(answer)


def ordered(version: str) -> tuple[int, ...] | None:
    """The version as the numbers to compare it by ("0.3.0" -> (0, 3, 0)), or None when it is not
    of that shape: the platform's is checked at the boundary, so only this se's own can be one —
    a build somebody made with a version string of their own — and then se says nothing."""
    return tuple(int(part) for part in version.split(".")) if VERSION.fullmatch(version) else None


def newer(theirs: str, ours: str) -> bool:
    """Whether `theirs` is a later version than `ours`."""
    there, here = ordered(theirs), ordered(ours)
    return there is not None and here is not None and there > here


def last_checked(out: Output, path: Path) -> datetime | None:
    """When se last asked, as the note says; None when there is no note, or the note is not one se
    wrote (the next check replaces it). A note se cannot read is said out loud, as one it cannot
    write is: until that is fixed se asks the platform after every command."""
    if not path.exists():
        return None
    try:
        note = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        out.notice("version_note_unreadable", _("se cannot read {path}, so it asks the platform again after every command until that is fixed ({error})").format(
            path=path, error=error))
        return None
    except ValueError:
        return None
    if not isinstance(note, dict) or not isinstance(note.get("checked"), str):
        return None
    try:
        moment = datetime.fromisoformat(note["checked"])
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else None


def _write(out: Output, path: Path, now: datetime, version: str | None) -> None:
    """Writes this check down: when it was made, and what it saw (nothing, when it failed)."""
    try:
        write_config(path, {"checked": now.isoformat(), "version": version})
    except OSError as error:
        out.notice("version_note_unwritable", _("se cannot write {path}, so it checks again on every command until that is fixed ({error})").format(
            path=path, error=error))


async def _ask(context: Context, settings: Settings) -> str:
    """The version of se the platform runs, asked for in its own right: no key, one try, a short wait."""
    client = Client(base_url=settings.api, services=settings.services, client=CLIENT, retry=Retry(attempts=1), timeout=CHECK_SECONDS,
                    transport=context.transport)
    async with client:
        try:
            return (await platform_se(client)).version
        except (ApiError, ApiConnectionError) as error:
            raise from_failure(error) from error


def check(context: Context, command: str | None) -> None:
    """Once a day, after the command has printed its own result, asks the platform which se it runs
    and says one line when that one is newer than this se. Nothing is asked with --json or -q, which
    print only what a program reads; by `se update`, which has just asked itself; by an se that was
    never told where the platform is; or in a member sandbox, whose se comes from the image the
    platform replaces — the image and the platform are released apart, so a sandbox may see a newer
    version for a while and can do nothing about it. A check that fails says so in one line and
    leaves the command's own result and exit code alone."""
    out = context.out
    if out.json_mode or out.quiet or command == "update" or install.in_sandbox():
        return
    path = context.home / NOTE_FILE
    now = datetime.now(UTC)
    last = last_checked(out, path)
    # A check made within the day. A note from ahead of now — a clock that was wrong, a home
    # directory carried from another computer — is not one, and asking again replaces it.
    if last is not None and timedelta() <= now - last < DAY:
        return
    try:
        settings = context.settings
        if settings.api is None:
            return
        version = asyncio.run(_ask(context, settings))
    except CliError as error:
        out.progress(_("se could not check which se the platform runs ({code})").format(code=error.code))
        _write(out, path, now, None)
        return
    except KeyboardInterrupt:
        # The person has stopped waiting, and this check is nobody's errand but se's own. The
        # attempt is written down, so the next command does not make them wait again.
        _write(out, path, now, None)
        return
    _write(out, path, now, version)
    if newer(version, __version__):
        said = (_("se {current} is older than the se the platform runs ({platform}): it updates itself in the background, or run se update to do it now")
                if autoupdate.allowed(context.home, context.environ) else _("se {current} is older than the se the platform runs ({platform}): run se update"))
        out.progress(said.format(current=__version__, platform=version))

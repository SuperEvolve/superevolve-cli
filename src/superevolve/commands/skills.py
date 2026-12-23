"""se skill install|update|sync|list|uninstall: the SuperEvolve skills (the open SKILL.md format) put
into the skills directory of Claude Code, Codex or Cursor.

The CLI-coupled SuperEvolve skills ship inside `se` itself so the skills and CLI stay version-locked
and `se skill install` works offline with no account or network required (`channel = "builtin"`).
Pass `--channel prod` or `--channel beta` to fetch a published cloud bundle instead
(`GET /v1/packages/agent-packages/{channel}`), verified against the pointer's SHA-256, or `--from`
to install a bundle or directory from disk. `sync` always tracks a cloud channel (default `prod`)
and does nothing when the channel still points at the version installed, which is what the session
service runs before every turn of the hosted main agent.

Each skills directory gets `.superevolve-skills.json`: where the skills came from and which ones
`se` put there. Install and update replace only those, remove those a newer bundle no longer has,
and refuse to overwrite a skill directory `se` did not put there (`skills_conflict`). List reads the
records; uninstall removes the skills a record names, and the record."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import tarfile
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from superevolve_sdk import (
    agent_packages_pointer,
    download_agent_packages,
    models,
    sha256_of,
)

from .. import __version__
from ..context import Context
from ..errors import INTEGRITY, REFUSED, USAGE, CliError, invalid_input, usage
from ..i18n import _, ngettext
from ..output import Result, Table

RECORD = ".superevolve-skills.json"
BUILTIN_CHANNEL = "builtin"
IGNORED_SKILL_NAMES = {"__pycache__", ".DS_Store"}
# The skills directory of each tool, in the user's home and in a project.
TARGETS = {"claude": ".claude/skills", "codex": ".agents/skills", "cursor": ".cursor/skills", "agents": ".agents/skills"}
DEFAULT_TARGETS = ("claude", "agents")
# The tool that reads each target's skills directory; the shared one of agents is read by Codex and Cursor (install says so).
READERS = {"claude": "Claude Code", "codex": "Codex", "cursor": "Cursor"}
# A skill's name as the Agent Skills specification allows it (agentskills.io/specification).
SKILL_NAME = re.compile(r"^(?=.{1,64}$)[a-z0-9]+(-[a-z0-9]+)*$")
CHANNEL = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
# In a package directory (sync --package-dir): the version in use, a link to the directory named by its digest.
CURRENT = "current"


@dataclass(frozen=True)
class Bundle:
    root: Path
    origin: str
    sha256: str | None
    channel: str | None

    def shown(self) -> str:
        """Where the bundle came from, as a person reads it; `origin` is stored and never changes with the language."""
        if self.channel == BUILTIN_CHANNEL:
            return _("built-in skills (se {version})").format(version=__version__)
        return _("channel {channel}").format(channel=self.channel) if self.channel else self.origin


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    skills = subcommands.add_parser("skill", parents=[common], help=_("install the SuperEvolve skills into Claude Code, Codex and Cursor")).add_subparsers(dest="action", metavar=_("<action>"), required=True)
    actions = (("install", install_command, _("install the skills")), ("update", update_command, _("update the installed skills")),
               ("sync", sync_command, _("install only when the channel points at another version (the hosted agent runs this before every turn)")),
               ("list", list_command, _("list where the skills are installed: the skills, their channel and version")),
               ("uninstall", uninstall_command, _("remove the skills se installed, and its install record")))
    for action, handler, summary in actions:
        parser = skills.add_parser(action, parents=[common], help=summary)
        place_help = (_("where to install: {targets}, or a directory; may be given more than once; defaults to claude and agents (all three tools read those)")
                      if action in ("install", "sync") else _("where to look: {targets}, or a directory; may be given more than once; defaults to every one of them"))
        parser.add_argument("--target", action="append", metavar="TARGET", help=place_help.format(targets=", ".join(TARGETS)))
        parser.add_argument("--project", action="store_true", help=_("the project in the current directory (.claude/skills and so on) instead of your home directory"))
        parser.set_defaults(handler=handler)
        if action in ("list", "uninstall"):
            continue
        if action == "sync":
            # For the hosted agent's own image only: where it reads its system prompt.
            parser.add_argument("--package-dir", metavar="DIR", help=argparse.SUPPRESS)
            parser.add_argument("--channel", default=None, help=_("the channel (prod, beta); default prod"))
        else:
            parser.add_argument("--from", dest="source", metavar="PATH", help=_("install from a skills bundle (tar.gz) or a directory on this computer; without it, install the skills built into se"))
            parser.add_argument("--sha256", help=_("check the SHA-256 of the tar.gz given with --from"))
            parser.add_argument("--channel", default=None, help=_("install from a cloud channel (prod, beta) instead of the built-in skills shipped with se"))


def channel_of(args: argparse.Namespace, default: str = "prod") -> str:
    channel = args.channel or default
    if not CHANNEL.match(channel):
        raise usage(_("{channel} is not a channel name: use lowercase letters, digits and hyphens, at most 32").format(channel=channel))
    return channel


async def channel_bundle(context: Context, channel: str, scratch: Path, pointer: models.PackagePointer | None = None) -> Bundle:
    """The version the channel points at, kept only when its bytes have the pointer's SHA-256, unpacked
    into `scratch`. `pointer` is the one already read, if any."""
    async with context.client() as client:
        pointer = pointer or await agent_packages_pointer(client, channel)
        archive = scratch / "bundle.tar.gz"
        await download_agent_packages(client, pointer, archive)
    _unpack(archive, scratch / "bundle")
    return Bundle(scratch / "bundle", f"channel {channel}", pointer.sha256, channel)


def targets_of(context: Context, args: argparse.Namespace, default: tuple[str, ...] = DEFAULT_TARGETS) -> list[tuple[str, Path]]:
    base = context.cwd if args.project else context.home
    chosen = []
    for target in args.target or default:
        directory = base / TARGETS[target] if target in TARGETS else context.path(target)
        if all(directory != seen for _target, seen in chosen):
            chosen.append((target, directory))
    return chosen


def _unpack(path: Path, into: Path) -> None:
    try:
        with tarfile.open(path, "r:*") as archive:
            archive.extractall(into, filter="data")
    except (tarfile.TarError, OSError) as error:
        raise CliError("skills_bundle_invalid", _("cannot unpack the skills bundle {path}: {error}").format(path=path, error=error), USAGE) from error


def builtin_bundle() -> Bundle:
    """The CLI-coupled skills shipped directly inside this installed version of `se`."""
    packaged = Path(__file__).resolve().parents[1] / "_builtin"
    root = packaged if (packaged / "skills").is_dir() else Path(__file__).resolve().parents[3]
    skills_dir = root / "skills"
    if not skills_dir.is_dir():
        raise CliError("skills_bundle_invalid", _("this installation of se has no built-in skills directory"), USAGE)
    hasher = hashlib.sha256()
    for path in sorted(skills_dir.rglob("*")):
        if any(part in IGNORED_SKILL_NAMES for part in path.parts) or path.suffix in (".pyc", ".pyo"):
            continue
        if path.is_file():
            rel = path.relative_to(skills_dir).as_posix()
            hasher.update(rel.encode("utf-8"))
            hasher.update(b"\0")
            hasher.update(hashlib.sha256(path.read_bytes()).digest())
            hasher.update(b"\n")
    return Bundle(root, f"builtin se {__version__}", hasher.hexdigest(), BUILTIN_CHANNEL)


async def fetch(context: Context, args: argparse.Namespace, channel: str, scratch: Path) -> Bundle:
    if args.source is None:
        if args.sha256 is not None:
            raise usage(_("--sha256 goes only with --from"))
        if channel == BUILTIN_CHANNEL:
            return builtin_bundle()
        return await channel_bundle(context, channel, scratch)
    path = context.path(args.source)
    if path.is_dir():
        if args.sha256 is not None:
            raise usage(_("--sha256 is only for a tar.gz bundle; a directory has no digest"))
        return Bundle(path, f"--from {path}", None, None)
    if not path.is_file():
        raise invalid_input(_("--from {path}: no such file or directory").format(path=args.source))
    digest = sha256_of(path)
    if args.sha256 is not None and digest != args.sha256.lower():
        raise CliError("digest_mismatch", _("the SHA-256 of {path} is {actual}, not {expected}").format(path=path, actual=digest, expected=args.sha256.lower()), INTEGRITY, extra={"expected": args.sha256.lower(), "actual": digest})
    _unpack(path, scratch)
    return Bundle(scratch, f"--from {path}", digest, None)


def skills_in(bundle: Bundle) -> dict[str, Path]:
    folder = bundle.root / "skills"
    if not folder.is_dir():
        raise CliError("skills_bundle_invalid", _("{origin} has no skills/ directory (a skills bundle holds skills/<name>/SKILL.md)").format(origin=bundle.shown()), USAGE)
    found = {}
    for skill in sorted(path for path in folder.iterdir() if path.is_dir()):
        if not SKILL_NAME.match(skill.name) or not (skill / "SKILL.md").is_file():
            raise CliError("skills_bundle_invalid", _("skills/{name} in {origin} is not a skill: its name may use only lowercase letters, digits and hyphens, and it must hold a SKILL.md").format(name=skill.name, origin=bundle.shown()), USAGE)
        found[skill.name] = skill
    if not found:
        raise CliError("skills_bundle_invalid", _("skills/ in {origin} holds no skills").format(origin=bundle.shown()), USAGE)
    return found


def read_record(directory: Path) -> dict[str, Any] | None:
    path = directory / RECORD
    if not path.exists():
        return None
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise CliError("skills_record_invalid", _("{path} is not JSON ({error}): delete it and install again").format(path=path, error=error), USAGE) from error
    if (not isinstance(record, dict) or not isinstance(record.get("channel"), str) or not isinstance(record.get("skills"), list)
            or not all(isinstance(name, str) and SKILL_NAME.match(name) for name in record["skills"])):
        raise CliError("skills_record_invalid", _("{path} is not an install record se wrote: delete it and install again").format(path=path), USAGE)
    return record


def plan(directory: Path, skills: dict[str, Path]) -> list[str]:
    """The skills se put into a directory before (from its record), after checking that no skill of
    the bundle would overwrite one se did not put there."""
    owned = (read_record(directory) or {"skills": []})["skills"]
    taken = [name for name in skills if (directory / name).exists() and name not in owned]
    if taken:
        raise CliError("skills_conflict", _("se will not overwrite {names} in {directory}, which it did not install: move them away and install again (nothing was changed)").format(directory=directory, names=_(", ").join(taken)), REFUSED)
    return owned


def place(directory: Path, owned: list[str], skills: dict[str, Path], bundle: Bundle, channel: str) -> dict[str, Any]:
    """Puts the bundle's skills into one skills directory, replacing those se put there before."""
    directory.mkdir(parents=True, exist_ok=True)
    removed = sorted(set(owned) - set(skills))
    for name in [*skills, *removed]:
        if (directory / name).exists():
            shutil.rmtree(directory / name)
    for name, source in skills.items():
        shutil.copytree(source, directory / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".DS_Store"))
    entry = {"source": bundle.origin, "sha256": bundle.sha256, "channel": bundle.channel or channel, "skills": sorted(skills),
             "installed_at": datetime.now(UTC).isoformat(timespec="seconds")}
    (directory / RECORD).write_text(json.dumps(entry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"directory": str(directory), "installed": sorted(skills), "removed": removed}


def install(bundle: Bundle, targets: list[tuple[str, Path]], channel: str) -> Result:
    """Puts the bundle's skills into every target, after checking all of them for conflicts."""
    skills = skills_in(bundle)
    owned = [plan(directory, skills) for _target, directory in targets]
    placed = [{"target": target, **place(directory, before, skills, bundle, channel)} for (target, directory), before in zip(targets, owned, strict=True)]
    names = _(", ").join(skills)
    if bundle.sha256:
        headline = ngettext("Installed {count} skill ({names}) from {origin}, sha256 {sha256}:", "Installed {count} skills ({names}) from {origin}, sha256 {sha256}:", len(skills))
    else:
        headline = ngettext("Installed {count} skill ({names}) from {origin}:", "Installed {count} skills ({names}) from {origin}:", len(skills))
    lines = [headline.format(count=len(skills), names=names, origin=bundle.shown(), sha256=bundle.sha256)]
    for item in placed:
        reader = _("Codex and Cursor") if item["target"] == "agents" else READERS.get(str(item["target"]), "")
        lines.append(f"  {item['directory']}" + (_(" (read by {readers})").format(readers=reader) if reader else "")
                     + (_("; removed {names}, which the bundle no longer has").format(names=_(", ").join(item["removed"])) if item["removed"] else ""))
    return Result(data={"source": bundle.origin, "sha256": bundle.sha256, "skills": sorted(skills), "targets": placed}, lines=lines, brief=" ".join(sorted(skills)))


async def _apply(context: Context, args: argparse.Namespace, targets: list[tuple[str, Path]], channel: str) -> Result:
    scratch = Path(tempfile.mkdtemp(prefix="se-skills-"))
    try:
        return install(await fetch(context, args, channel, scratch), targets, channel)
    finally:
        shutil.rmtree(scratch)


async def install_command(context: Context, args: argparse.Namespace) -> Result:
    default_channel = BUILTIN_CHANNEL if args.source is None else "prod"
    return await _apply(context, args, targets_of(context, args), channel_of(args, default_channel))


async def update_command(context: Context, args: argparse.Namespace) -> Result:
    # Without --target, every tool's skills directory is looked at; a directory of one's own is named with --target.
    installed = [(target, directory, record) for target, directory in targets_of(context, args, tuple(TARGETS)) if (record := read_record(directory)) is not None]
    if not installed:
        raise CliError("skills_not_installed", _("the SuperEvolve skills are not installed in any of these directories: run se skill install first"), REFUSED)
    channels = sorted({record["channel"] for _target, _directory, record in installed})
    if args.channel is None and len(channels) > 1:
        raise usage(_("the installed skills come from different channels ({channels}): choose one with --channel").format(channels=_(", ").join(channels)))
    channel = channel_of(args, channels[0])
    return await _apply(context, args, [(target, directory) for target, directory, _record in installed], channel)


def kept_version(package_dir: Path) -> str | None:
    """The digest of the version a package directory has in use, if it has one."""
    link = package_dir / CURRENT
    if not link.is_symlink():
        return None
    name = os.readlink(link)
    return name if SHA256.match(name) and (package_dir / name).is_dir() else None


def keep(package_dir: Path, bundle: Bundle) -> None:
    """Puts the whole bundle (skills/, hosted/) at `package_dir/<sha256>`, switches `current` to it in
    one rename, then removes every other version: only what is in use stays. The caller holds the
    directory's lock (the session service runs sync under flock)."""
    digest = str(bundle.sha256)
    package_dir.mkdir(parents=True, exist_ok=True)
    version = package_dir / digest
    if not version.is_dir():
        staging = package_dir / f".{digest}.{os.getpid()}"
        shutil.copytree(bundle.root, staging)
        staging.rename(version)
    link = package_dir / f".{CURRENT}.{os.getpid()}"
    link.symlink_to(digest)
    link.replace(package_dir / CURRENT)
    for entry in package_dir.iterdir():
        if entry.name in (CURRENT, digest):
            continue
        if entry.is_dir() and not entry.is_symlink():
            shutil.rmtree(entry)
        else:
            entry.unlink()


def up_to_date(targets: list[tuple[str, Path]], pointer: models.PackagePointer, channel: str, package_dir: Path | None) -> bool:
    """Whether every target holds the pointer's version from this channel, each of its skills still
    there, and the package directory (if any) has it in use."""
    for _target, directory in targets:
        record = read_record(directory)
        if record is None or record.get("sha256") != pointer.sha256 or record["channel"] != channel:
            return False
        if not all((directory / name / "SKILL.md").is_file() for name in record["skills"]):
            return False
    return package_dir is None or kept_version(package_dir) == pointer.sha256


async def sync_command(context: Context, args: argparse.Namespace) -> Result:
    channel = channel_of(args)
    targets = targets_of(context, args)
    package_dir = context.path(args.package_dir) if args.package_dir else None
    async with context.client() as client:
        pointer = await agent_packages_pointer(client, channel)
    where = {"channel": channel, "sha256": pointer.sha256, "package_dir": str(package_dir) if package_dir else None}
    if up_to_date(targets, pointer, channel, package_dir):
        return Result(data={"changed": False, **where, "targets": [{"target": target, "directory": str(directory)} for target, directory in targets]},
                      lines=[_("Channel {channel} is still at sha256 {sha256}, which is installed; nothing changed").format(channel=channel, sha256=pointer.sha256)], brief=pointer.sha256)
    scratch = Path(tempfile.mkdtemp(prefix="se-skills-"))
    try:
        bundle = await channel_bundle(context, channel, scratch, pointer)
        installed = install(bundle, targets, channel)
        if package_dir is not None:
            keep(package_dir, bundle)
    finally:
        shutil.rmtree(scratch)
    lines = [*installed.lines, *([_("The whole bundle is at {path}").format(path=package_dir / CURRENT)] if package_dir else [])]
    return Result(data={"changed": True, **where, **installed.data}, lines=lines, brief=pointer.sha256)


def installed(context: Context, args: argparse.Namespace) -> list[tuple[str, Path, dict[str, Any]]]:
    """Every chosen skills directory (all of them by default) that has an install record, with it."""
    return [(target, directory, record) for target, directory in targets_of(context, args, tuple(TARGETS)) if (record := read_record(directory)) is not None]


async def list_command(context: Context, args: argparse.Namespace) -> Result:
    found = installed(context, args)
    entries = [{"target": target, "directory": str(directory), **record} for target, directory, record in found]
    if not found:
        return Result(data={"installed": []}, lines=[_("The SuperEvolve skills are not installed in any of these directories: se skill install")], brief="")
    rows = [[str(directory), _(", ").join(record["skills"]), record["channel"], (record["sha256"] or "-")[:12], record["installed_at"]]
            for _target, directory, record in found]
    table = Table(headers=[_("Directory"), _("Skills"), _("Channel"), "sha256", _("Installed")], rows=rows)
    return Result(data={"installed": entries}, table=table, brief=" ".join(str(directory) for _target, directory, _record in found))


async def uninstall_command(context: Context, args: argparse.Namespace) -> Result:
    found = installed(context, args)
    removed = []
    for target, directory, record in found:
        for name in record["skills"]:
            if (directory / name).exists():
                shutil.rmtree(directory / name)
        (directory / RECORD).unlink()
        removed.append({"target": target, "directory": str(directory), "skills": record["skills"]})
    if not removed:
        return Result(data={"removed": []}, lines=[_("The SuperEvolve skills are not installed in any of these directories; nothing was removed")], brief="")
    lines = [_("Removed {names} from {directory}").format(names=_(", ").join(item["skills"]), directory=item["directory"]) for item in removed]
    return Result(data={"removed": removed}, lines=lines, brief=" ".join(item["directory"] for item in removed))

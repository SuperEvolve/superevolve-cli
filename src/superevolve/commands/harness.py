"""Named, immutable harness versions of the workspace: list, show, pull, push on top of what was
pulled, and anonymous candidates. Which version an evolution project uses is Molt's (se evolve)."""

from __future__ import annotations

import argparse
import json
import tempfile
from dataclasses import asdict
from pathlib import Path

from superevolve_sdk import (
    DownloadedHarness,
    download_harness_archive,
    models,
    push_harness_version,
)

from ..context import Context, packed, write_whole
from ..errors import REFUSED, USAGE, CliError, invalid_input
from ..i18n import _, ngettext
from ..output import Result, Table
from .datasets import _unpack
from .runs import candidate_command

REF = "NAME[@vN]"


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    parser = subcommands.add_parser("harness", parents=[common], help=_("manage the workspace's harnesses and their versions"))
    sub = parser.add_subparsers(dest="harness_command", required=True)
    listing = sub.add_parser("list", parents=[common], help=_("list the harnesses and their latest versions"))
    listing.set_defaults(handler=list_command)
    versions = sub.add_parser("versions", parents=[common], help=_("list every saved version of a harness"))
    versions.add_argument("name")
    versions.set_defaults(handler=versions_command)
    show = sub.add_parser("show", parents=[common], help=_("show a version's files and summary; without @vN, the latest version"))
    show.add_argument("ref", metavar=REF)
    show.set_defaults(handler=show_command)
    pull = sub.add_parser("pull", parents=[common], help=_("pull a version into an empty directory, and note its version, digest and workspace beside the directory"))
    pull.add_argument("ref", metavar=REF)
    pull.add_argument("-o", "--to")
    pull.set_defaults(handler=pull_command)
    push = sub.add_parser("push", parents=[common], help=_("create a harness, or push back a pulled directory you edited (to the workspace it was pulled from)"))
    push.add_argument("name")
    push.add_argument("directory")
    push.add_argument("--agent", choices=tuple(models.StartEvalRunRequestAgentName),
                      help=_("the driver this version uses; defaults to the pulled version's, or for a new harness is told from the directory's files (give it when it cannot be told)"))
    push.add_argument("-m", "--message")
    push.set_defaults(handler=push_command)
    candidate = sub.add_parser("candidate", parents=[common], help=_("upload a one-off package to try (a directory or a tar.gz) and print its candidate id"))
    candidate.add_argument("path")
    candidate.set_defaults(handler=candidate_command)


def version_of(ref: str) -> tuple[str, str]:
    """NAME[@vN] as the archive's path names it: the name and vN, or latest. The service checks both."""
    name, separator, version = ref.partition("@")
    return name, version if separator else "latest"


async def list_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        entries = await client.get("/v1/harnesses", model=models.ListHarnessesResponse200)
    table = Table(headers=[_("Harness"), _("Latest"), _("Driver")], rows=[[h.name, f"v{h.latest_version}", h.agent or "-"] for h in entries.harnesses])
    return Result(data=entries.to_dict(), table=table, brief=str(len(entries.harnesses)))


async def versions_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        entry = await client.get("/v1/harnesses/{name}", path={"name": args.name}, model=models.Harness)
    table = Table(headers=[_("Version"), _("Driver"), _("Source"), "SHA-256"], rows=[[f"{v.name}@v{v.version}", v.agent, v.source, v.sha256] for v in entry.versions])
    return Result(data=entry.to_dict(), table=table, brief=str(entry.latest_version))


async def show_command(context: Context, args: argparse.Namespace) -> Result:
    name, version = version_of(args.ref)
    async with context.client() as client:
        row = await client.get("/v1/harnesses/{name}/versions/{version}", path={"name": name, "version": version}, model=models.HarnessVersion)
    lines = [f"{row.name}@v{row.version}  {row.agent}  {row.sha256}"]
    lines.extend(ngettext("{path}  {size} byte", "{path}  {size} bytes", item.size).format(path=item.path, size=item.size) for item in row.files)
    return Result(data=row.to_dict(), lines=lines, brief=row.sha256)


def _receipt(directory: Path) -> Path:
    return directory.with_name(f".{directory.name}.se-harness.json")


def _save(directory: Path, base: DownloadedHarness) -> None:
    try:
        write_whole(_receipt(directory), json.dumps(asdict(base)))
    except OSError as exc:
        raise CliError("base_unwritten", _("v{version} is saved in the cloud, but its digest could not be saved on this computer: pull it again").format(version=base.version), USAGE) from exc


def _load(directory: Path, name: str) -> DownloadedHarness | None:
    """The pulled version the directory was edited from. The service checks its version, sha256,
    workspace and agent when the push arrives; this checks that it is this harness's."""
    path = _receipt(directory)
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeError) as exc:
        raise invalid_input(_("cannot read {path}").format(path=path)) from exc
    try:
        base = DownloadedHarness(**json.loads(raw))
    except (TypeError, ValueError) as exc:
        raise invalid_input(_("{path} is not a version record se harness pull wrote: pull again into a new directory").format(path=path)) from exc
    if base.name != name:
        raise invalid_input(_("{directory} was pulled from the harness {name}, so it can only be pushed back to {name}").format(directory=directory, name=base.name))
    return base


async def pull_command(context: Context, args: argparse.Namespace) -> Result:
    name, version = version_of(args.ref)
    into = context.path(args.to or name)
    if into.exists() and (not into.is_dir() or any(into.iterdir())):
        raise CliError("directory_not_empty", _("{path} is not empty: give an empty directory").format(path=into), REFUSED)
    into.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=into.parent) as tmp:
        archive = Path(tmp) / "harness.tar.gz"
        async with context.client() as client:
            base = await download_harness_archive(client, name, version, archive)
        staged = Path(tmp) / "source"
        _unpack(archive, staged, name)
        staged.rename(into)
        _save(into, base)
    return Result(data=asdict(base) | {"path": str(into)}, lines=[_("Pulled {name}@v{version} into {path}").format(name=name, version=base.version, path=into)], brief=str(into))


async def push_command(context: Context, args: argparse.Namespace) -> Result:
    directory = context.path(args.directory)
    if not directory.is_dir():
        raise invalid_input(_("{path} is not a directory: use se harness push NAME DIR").format(path=args.directory))
    base = _load(directory, args.name)
    # A pulled copy goes back to the workspace it came from, unless --workspace names another.
    with packed(directory) as archive:
        async with context.client(workspace_id=None if base is None else base.workspace_id) as client:
            row = await push_harness_version(client, args.name, archive, base=base, agent=args.agent, message=args.message)
    _save(directory, DownloadedHarness(row.workspace_id, row.name, row.version, row.sha256, row.agent))
    return Result(data=row.to_dict(), lines=[_("Saved {name}@v{version} ({agent})").format(name=row.name, version=row.version, agent=row.agent)], brief=f"{row.name}@v{row.version}")

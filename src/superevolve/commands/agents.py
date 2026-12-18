"""Public Agent Plaza discovery, inspection, archive pull, and one-shot clone into a workspace."""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path
from typing import Any

from superevolve_sdk import download_plaza_agent_archive, models

from ..context import Context
from ..errors import REFUSED, CliError
from ..i18n import _, ngettext, spoken
from ..output import Result, Table
from .datasets import _unpack
from .harness import version_of


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    parser = subcommands.add_parser("agents", parents=[common], help=_("browse the public Agent Plaza, inspect an agent, and clone it into the workspace"))
    sub = parser.add_subparsers(dest="agents_command", required=True)

    listing = sub.add_parser("list", parents=[common], help=_("list the agents of the public Agent Plaza"))
    listing.add_argument("--category", help=_("only agents in this category"))
    listing.add_argument("--driver", choices=tuple(models.StartEvalRunRequestAgentName), help=_("only agents that run on this driver"))
    listing.add_argument("--portable", action="store_true", help=_("only portable agents, which run on any driver"))
    listing.set_defaults(handler=list_command)

    show = sub.add_parser("show", parents=[common], help=_("show a Plaza agent's metadata, versions and files"))
    show.add_argument("name")
    show.set_defaults(handler=show_command)

    clone = sub.add_parser("clone", parents=[common], help=_("clone a Plaza agent into the workspace as a harness you can evaluate and evolve"))
    clone.add_argument("name", help=_("the agent's name on the Plaza"))
    clone.add_argument("--as", dest="target_name", help=_("the harness name in the workspace; defaults to the agent's name"))
    clone.add_argument("--version", help=_("a version tag, vN or latest; defaults to the latest version"))
    clone.add_argument("--agent", choices=tuple(models.StartEvalRunRequestAgentName),
                       help=_("the driver to run it with (a portable agent takes any driver it lists)"))
    clone.add_argument("-m", "--message", help=_("a note for this import"))
    clone.set_defaults(handler=clone_command)

    pull = sub.add_parser("pull", parents=[common], help=_("download a Plaza agent's package and unpack it into a local directory"))
    pull.add_argument("ref", metavar="NAME[@VERSION]")
    pull.add_argument("-o", "--to", help=_("the directory to unpack into; defaults to a new directory named after the agent"))
    pull.set_defaults(handler=pull_command)


def _meta(raw: dict[str, Any]) -> dict[str, Any]:
    meta = raw.get("display_metadata")
    return meta if isinstance(meta, dict) else {}


def _categories_of(raw: dict[str, Any]) -> list[str]:
    meta = _meta(raw)
    cats = meta.get("categories")
    if isinstance(cats, list):
        return [str(c) for c in cats if isinstance(c, str) and c.strip()]
    domain = meta.get("domain")
    return [domain] if isinstance(domain, str) and domain.strip() else []


def _title_of(raw: dict[str, Any]) -> str:
    """The title in the language se speaks, else the other one, else the agent's name."""
    meta = _meta(raw)
    keys = ("title_zh", "title") if spoken() == "zh" else ("title", "title_zh")
    return next((meta[key] for key in keys if meta.get(key)), raw["name"])


def _drivers_of(raw: dict[str, Any]) -> str:
    if raw["portable"]:
        return _("portable ({drivers})").format(drivers=",".join(raw["compatible_drivers"]))
    return raw["agent"]


async def list_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        resp = await client.get("/v1/harnesses/plaza", model=models.ListPlazaAgentsResponse200)
    data = resp.to_dict()
    agents = list(data.get("agents", []))
    if args.portable:
        agents = [a for a in agents if a.get("portable")]
    if args.driver:
        agents = [
            a for a in agents
            if a.get("agent") == args.driver or (a.get("portable") and args.driver in (a.get("compatible_drivers") or []))
        ]
    if args.category:
        needle = args.category.strip().lower()
        agents = [a for a in agents if any(needle in c.lower() for c in _categories_of(a))]

    rows = [[item["name"], item["version_tag"], _drivers_of(item), _title_of(item), ",".join(_categories_of(item))] for item in agents]
    table = Table(headers=[_("Agent"), _("Version"), _("Driver"), _("Title"), _("Categories")], rows=rows)
    return Result(data={"agents": agents}, table=table, brief=str(len(agents)))


async def show_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        detail = await client.get("/v1/harnesses/plaza/{name}", path={"name": args.name}, model=models.PlazaAgentDetail)
    data = detail.to_dict()
    lines = [f"{detail.name} ({_title_of(data)})  {detail.version_tag}  {_drivers_of(data)}  {detail.sha256}"]
    if detail.description:
        lines.append(detail.description)
    if detail.source_repo:
        commit_part = f"@{detail.source_commit[:7]}" if isinstance(detail.source_commit, str) else ""
        lines.append(_("Source: {source}").format(source=f"{detail.source_repo}{commit_part}"))
    lines.extend("  " + ngettext("{path}  {size} byte", "{path}  {size} bytes", f.size).format(path=f.path, size=f.size) for f in detail.files)
    return Result(data=data, lines=lines, brief=detail.version_tag)


async def clone_command(context: Context, args: argparse.Namespace) -> Result:
    body: dict[str, Any] = {}
    if args.target_name:
        body["name"] = args.target_name
    if args.version:
        body["version"] = args.version
    if args.agent:
        body["agent"] = args.agent
    if args.message:
        body["message"] = args.message
    async with context.client() as client:
        row = await client.post(
            "/v1/harnesses/plaza/{name}/clone",
            path={"name": args.name},
            json=body,
            model=models.HarnessVersion,
        )
    done = (_("Cloned {name}@v{version}  driver: {agent}  {sha256}") if row.created
            else _("The workspace already has this version: {name}@v{version}  driver: {agent}  {sha256}"))
    return Result(
        data=row.to_dict(),
        lines=[done.format(name=row.name, version=row.version, agent=row.agent, sha256=row.sha256)],
        brief=f"{row.name}@v{row.version}",
    )


async def pull_command(context: Context, args: argparse.Namespace) -> Result:
    name, version = version_of(args.ref)
    into = context.path(args.to or name)
    if into.exists() and (not into.is_dir() or any(into.iterdir())):
        raise CliError("directory_not_empty", _("{path} is not empty: give an empty directory").format(path=into), REFUSED)
    into.parent.mkdir(parents=True, exist_ok=True)
    # Unpacked beside the target and renamed into place, so the target holds the whole version or nothing.
    with tempfile.TemporaryDirectory(dir=into.parent) as tmp:
        archive = Path(tmp) / "agent.tar.gz"
        async with context.client() as client:
            base = await download_plaza_agent_archive(client, name, version, archive)
        staged = Path(tmp) / "source"
        _unpack(archive, staged, name)
        staged.rename(into)
    return Result(
        data={"name": name, "version": base.version, "agent": base.agent, "sha256": base.sha256, "directory": str(into)},
        lines=[_("Pulled {name}@v{version} into {path}").format(name=name, version=base.version, path=into)],
        brief=str(into),
    )

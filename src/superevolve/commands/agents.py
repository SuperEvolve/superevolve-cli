"""Public Agent Plaza discovery, inspection, archive pull, and one-shot clone into a workspace."""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path
from typing import Any

from superevolve_sdk import download_plaza_agent_archive, models

from ..context import Context
from ..errors import invalid_input
from ..output import Result
from .datasets import _unpack
from .harness import version_of


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    parser = subcommands.add_parser("agents", parents=[common], help="浏览公开智能体广场、查看详情并一键导入工作区")
    sub = parser.add_subparsers(dest="agents_command", required=True)

    listing = sub.add_parser("list", parents=[common], help="列出全站公开智能体广场中的智能体")
    listing.add_argument("--category", help="按领域/分类过滤")
    listing.add_argument("--driver", choices=tuple(models.StartEvalRunRequestAgentName), help="按兼容驱动过滤")
    listing.add_argument("--portable", action="store_true", help="仅显示跨驱动通用的智能体")
    listing.set_defaults(handler=list_command)

    show = sub.add_parser("show", parents=[common], help="查看公开智能体的详细元数据、版本与文件清单")
    show.add_argument("name")
    show.set_defaults(handler=show_command)

    clone = sub.add_parser("clone", parents=[common], help="将公开广场的智能体克隆为本工作区可评测/可进化的配置")
    clone.add_argument("name", help="公开广场智能体名称")
    clone.add_argument("--as", dest="target_name", help="导入到工作区后的名称（默认同名）")
    clone.add_argument("--version", help="指定版本 tag、vN 或 latest（默认最新版）")
    clone.add_argument("--agent", choices=tuple(models.StartEvalRunRequestAgentName),
                       help="目标运行驱动（portable 智能体可任选兼容驱动）")
    clone.add_argument("-m", "--message", help="本次导入说明")
    clone.set_defaults(handler=clone_command)

    pull = sub.add_parser("pull", parents=[common], help="下载并解压公开智能体标准包到本地目录")
    pull.add_argument("ref", metavar="NAME[@VERSION]")
    pull.add_argument("-o", "--to", help="目标目录（默认当前目录下的同名目录）")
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

    lines: list[str] = []
    for item in agents:
        meta = _meta(item)
        title = meta.get("title_zh") or meta.get("title") or item["name"]
        driver_label = "portable(" + ",".join(item.get("compatible_drivers") or []) + ")" if item.get("portable") else item["agent"]
        cats = ",".join(_categories_of(item))
        suffix = f"  [{cats}]" if cats else ""
        lines.append(f"{item["name"]}  {item["version_tag"]}  {driver_label}  {title}{suffix}")
    return Result(data={"agents": agents}, lines=lines, brief=str(len(agents)))


async def show_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        detail = await client.get("/v1/harnesses/plaza/{name}", path={"name": args.name}, model=models.PlazaAgentDetail)
    data = detail.to_dict()
    meta = _meta(data)
    title = meta.get("title_zh") or meta.get("title") or detail.name
    driver_label = "portable" if detail.portable else str(detail.agent)
    lines = [f"{detail.name} ({title})  {detail.version_tag}  {driver_label}  {detail.sha256}"]
    if detail.description:
        lines.append(detail.description)
    if detail.source_repo:
        commit_part = f"@{detail.source_commit[:7]}" if isinstance(detail.source_commit, str) else ""
        lines.append(f"来源: {detail.source_repo}{commit_part}")
    lines.extend(f"  {f.path}  ({f.size} 字节)" for f in detail.files)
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
    verb = "已导入" if row.created else "工作区已有相同版本"
    return Result(
        data=row.to_dict(),
        lines=[f"{verb} {row.name}@v{row.version}  驱动: {row.agent}  {row.sha256}"],
        brief=f"{row.name}@v{row.version}",
    )


async def pull_command(context: Context, args: argparse.Namespace) -> Result:
    name, version = version_of(args.ref)
    target = context.path(args.to or name)
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise invalid_input(f"{target} 已存在且非空，请指定空目录或新路径")
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "agent.tar.gz"
        async with context.client() as client:
            base = await download_plaza_agent_archive(client, name, version, archive)
        target.mkdir(parents=True, exist_ok=True)
        _unpack(archive, target)
    return Result(
        data={"name": name, "version": base.version, "agent": base.agent, "sha256": base.sha256, "directory": str(target)},
        lines=[f"已拉取公开智能体 {name}@v{base.version} 到 {target}"],
        brief=str(target),
    )

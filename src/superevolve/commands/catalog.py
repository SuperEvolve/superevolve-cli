"""What the platform offers: se benchmark list|show|tasks (the benchmarks you can run, their tasks and
task details), se models, se environments and se runtimes."""

from __future__ import annotations

import argparse
import json
from typing import Any

from superevolve_sdk import models

from .. import text
from ..context import Context
from ..errors import REFUSED, UNAVAILABLE, CliError, usage
from ..i18n import _, spoken
from ..output import Result, Table

SPLIT_ORDER = ("train", "dev", "test")


def register_benchmarks(actions: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    """se benchmark list, show and tasks."""
    jsonl = _("print one full JSON object per line, ready to pipe into jq or rg")
    listing = actions.add_parser("list", parents=[common], help=_("list the benchmarks you can run, yours and the platform's, with each split's tasks"))
    listing.add_argument("--jsonl", action="store_true", help=jsonl)
    listing.set_defaults(handler=list_command)
    show = actions.add_parser("show", parents=[common], help=_("show one benchmark; with a task id, that task in full (instruction.md, metadata, files and version)"))
    show.add_argument("name", help=_("a benchmark name or version id"))
    show.add_argument("task_id", nargs="?", metavar="TASK", help=_("a task of the benchmark"))
    show.add_argument("--version", help=_("with TASK: a version; defaults to the benchmark's default version"))
    show.add_argument("--jsonl", action="store_true", help=jsonl)
    show.set_defaults(handler=show_command)
    tasks = actions.add_parser("tasks", parents=[common], help=_("list a benchmark's tasks and the split each is in"))
    tasks.add_argument("name", help=_("a benchmark name or version id"))
    tasks.add_argument("-s", "--split", help=_("only this split; leave it out for every split you can see"))
    tasks.add_argument("--version", help=_("a version; defaults to the benchmark's default version"))
    tasks.add_argument("--metadata", action="store_true", help=_("add each task's task.toml [metadata]"))
    tasks.add_argument("--jsonl", action="store_true", help=jsonl)
    tasks.set_defaults(handler=tasks_command)


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    """se models, se environments and se runtimes."""
    models_cmd = subcommands.add_parser("models", parents=[common], help=_("the priced models the platform's model gateway offers now (provider/model)"))
    models_cmd.set_defaults(handler=models_command)
    envs = subcommands.add_parser("environments", parents=[common], help=_(
        "the prepared environments this workspace can use, with their packages and drivers (a task names one in environment/se-environment.json)"))
    envs.set_defaults(handler=environments_command)
    runtimes = subcommands.add_parser("runtimes", parents=[common], help=_("the sandbox runtimes benchmarks and tasks can use"))
    runtimes.set_defaults(handler=runtimes_command)


def _no_jsonl_with_json(args: argparse.Namespace) -> None:
    if args.jsonl and (args.json or args.quiet):
        raise usage(_("--jsonl cannot be used with --json or --quiet"))


def _jsonl_lines(records: list[dict[str, Any]]) -> list[str]:
    return [json.dumps(record, ensure_ascii=False) for record in records]


def bench_table(benchmarks: list[dict[str, Any]]) -> Table:
    """A row per benchmark: its version, each split's tasks (a held-out split marked *), its description."""
    seen = list(dict.fromkeys(split for benchmark in benchmarks for split in benchmark.get("splits") or {}))
    splits = [split for split in SPLIT_ORDER if split in seen] + [split for split in seen if split not in SPLIT_ORDER]
    # A split held out anywhere gets a column of marks, so that its numbers stay aligned.
    marked = {split for benchmark in benchmarks for split in benchmark.get("holdout") or [] if split in (benchmark.get("splits") or {})}
    rows = []
    for benchmark in benchmarks:
        holdout, counts, cells = set(benchmark.get("holdout") or []), benchmark.get("splits") or {}, []
        for split in splits:
            info = counts.get(split)
            count = "-" if info is None else str(info.get("count", 0) if isinstance(info, dict) else info)
            cells.append(count + ("*" if split in holdout and info is not None else " " if split in marked else ""))
        metadata = benchmark.get("display_metadata") or {}
        keys = ("title_zh", "title") if spoken() == "zh" else ("title", "title_zh")
        title = metadata.get(keys[0]) or metadata.get(keys[1])
        name = str(benchmark.get("name", ""))
        display = f"{title} ({name})" if title and title != name else name
        tags = metadata.get("tags") or []
        if tags:
            display += " " + " ".join(f"[{tag}]" for tag in tags)
        rows.append([display, benchmark.get("version_tag") or f"v{benchmark.get('version')}", *cells, benchmark.get("description") or ""])
    return Table(headers=[_("Benchmark"), _("Version"), *splits, _("Description")], rows=rows, right=frozenset(range(2, 2 + len(splits))),
                 notes=[_("* {note}").format(note=text.held_out_note())] if marked else [])


def _catalog_result(catalog: dict[str, Any], chosen: list[dict[str, Any]], jsonl: bool) -> Result:
    data = {**catalog, "benchmarks": chosen}
    brief = " ".join(str(b.get("name", "")) for b in chosen)
    if jsonl:
        return Result(data=data, lines=_jsonl_lines(chosen), brief=brief)
    if not chosen:
        return Result(data=data, lines=[_("No benchmarks you can run yet")], brief=brief)
    return Result(data=data, table=bench_table(chosen), brief=brief)


async def list_command(context: Context, args: argparse.Namespace) -> Result:
    _no_jsonl_with_json(args)
    async with context.client() as client:
        catalog = await client.get("/v1/benchmarks")
    return _catalog_result(catalog, list(catalog.get("benchmarks") or []), args.jsonl)


def _task_detail_lines(detail: dict[str, Any]) -> list[str]:
    lines = [f"{detail.get('name', '')}@{detail.get('version', '')}  {detail.get('task_id', '')}  [{detail.get('split', '')}]"]
    metadata = detail.get("metadata") or {}
    if metadata:
        lines.append(f"metadata: {json.dumps(metadata, ensure_ascii=False)}")
    files = detail.get("files") or []
    if files:
        lines.append("files: " + ", ".join(f"{f['path']} ({f.get('size', 0)}B)" for f in files if isinstance(f, dict) and "path" in f))
    instruction = detail.get("instruction")
    if instruction:
        lines.append("")
        lines.append(instruction.rstrip())
    return lines


async def show_command(context: Context, args: argparse.Namespace) -> Result:
    _no_jsonl_with_json(args)
    if args.task_id is None and args.version is not None:
        raise usage(_("--version goes with a task: se benchmark show <benchmark> <task> --version <version>"))
    async with context.client() as client:
        if args.task_id is not None:
            query = {"version": args.version} if args.version is not None else {}
            detail = await client.get("/v1/benchmarks/{name}/tasks/{task_id}", path={"name": args.name, "task_id": args.task_id}, query=query)
            lines = _jsonl_lines([detail]) if args.jsonl else _task_detail_lines(detail)
            return Result(data=detail, lines=lines, brief=str(detail.get("task_id", args.task_id)))
        catalog = await client.get("/v1/benchmarks")
    chosen = [b for b in catalog.get("benchmarks") or [] if args.name in (b.get("name"), b.get("version_id"))]
    if not chosen:
        raise CliError("benchmark_not_found", _("no benchmark {name} (se benchmark list lists the ones you can use)").format(name=args.name), REFUSED)
    return _catalog_result(catalog, chosen, args.jsonl)


async def tasks_command(context: Context, args: argparse.Namespace) -> Result:
    _no_jsonl_with_json(args)
    query: dict[str, Any] = {}
    if args.split is not None:
        query["split"] = args.split
    if args.version is not None:
        query["version"] = args.version
    if args.metadata:
        query["include_metadata"] = "true"
    async with context.client() as client:
        payload = await client.get("/v1/benchmarks/{name}/tasks", path={"name": args.name}, query=query)
    items = payload.get("items")
    tasks = list(payload.get("tasks") or [])
    brief = str(payload.get("count", len(tasks)))
    if args.jsonl:
        if items is None and payload.get("split"):
            items = [{"split": payload["split"], "task_id": tid} for tid in tasks]
        if not isinstance(items, list) or len(items) != len(tasks) or any(not item.get("split") for item in items):
            raise CliError("invalid_response", _("the task list does not say each task's split"), UNAVAILABLE)
        return Result(data=payload, lines=_jsonl_lines([{"benchmark": payload["benchmark"], "version": payload["version"], **item} for item in items]), brief=brief)
    if isinstance(items, list):
        with_metadata = any("metadata" in item for item in items)
        rows = [[item["task_id"], item["split"], *([json.dumps(item.get("metadata"), ensure_ascii=False)] if with_metadata else [])] for item in items]
        table = Table(headers=[_("Task"), _("Split"), *([_("Metadata")] if with_metadata else [])], rows=rows)
        return Result(data=payload, table=table, brief=brief)
    return Result(data=payload, lines=tasks, brief=brief)


async def environments_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        answer = await client.get("/v1/environments", model=models.EnvironmentCatalog)
    brief = " ".join(env.ref for env in answer.environments)
    if not answer.environments:
        return Result(data=answer.to_dict(), lines=[_("This workspace has no preset environments.")], brief=brief)
    rows = [[env.ref, env.description, env.python, env.platform, ",".join(env.drivers),
             " ".join(f"{name}=={version}" for name, version in env.packages.to_dict().items())] for env in answer.environments]
    table = Table(headers=[_("Environment"), _("Description"), "Python", _("Platform"), _("Drivers"), _("Packages")], rows=rows)
    return Result(data=answer.to_dict(), table=table, brief=brief)


async def runtimes_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        answer = await client.get("/v1/runtimes", model=models.ListRuntimesResponse200)
    table = Table(headers=[_("Runtime"), _("Description")], rows=[[runtime.name, runtime.description] for runtime in answer.runtimes])
    return Result(data=answer.to_dict(), table=table, brief=" ".join(runtime.name for runtime in answer.runtimes))


async def models_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        answer = await client.get("/v1/models", model=models.ListModelsResponse200)
    items = answer.models
    brief = " ".join(m.id for m in items)
    if not items:
        return Result(data=answer.to_dict(), lines=[_("(the platform's model gateway has no priced models yet)")], brief=brief)
    table = Table(headers=[_("Model"), ""], rows=[[m.id, _("default") if m.is_default else ""] for m in items])
    return Result(data=answer.to_dict(), table=table, brief=brief)

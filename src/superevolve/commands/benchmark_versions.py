"""se benchmark versions|diff|checks: a benchmark's versions in the cloud, what changed between two, and
where each task of a version stands on the four quality checks."""

from __future__ import annotations

import argparse
from typing import Any

from .. import text
from ..context import Context
from ..errors import invalid_input
from ..i18n import _, ngettext
from ..output import Result, Table
from .datasets import uploaded_command


def register(actions: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    versions = actions.add_parser("versions", parents=[common], help=_(
        "list every version of a benchmark: what changed, its splits and a summary of its checks; without a name, every version of each benchmark you uploaded and the space they use"))
    versions.add_argument("name", nargs="?", help=_("the benchmark's name"))
    versions.set_defaults(handler=versions_command)
    diff = actions.add_parser("diff", parents=[common], help=_("compare two versions: tasks added, removed and changed, and how their files differ"))
    diff.add_argument("name", help=_("the benchmark's name"))
    diff.add_argument("from_version", help=_("the version to compare from (e.g. v0.1 or 1)"))
    diff.add_argument("to_version", help=_("the version to compare to (e.g. v0.2 or 2)"))
    diff.set_defaults(handler=diff_command)
    checks = actions.add_parser("checks", parents=[common], help=_(
        "show where each task of a published version stands on the four quality checks (format, runs in sandbox, model trials, AI review)"))
    checks.add_argument("target", help=_("a benchmark or one of its versions, e.g. my-bench@v0.1"))
    checks.set_defaults(handler=checks_command)


def parse_benchmark_ref(ref: str) -> tuple[str, str | None]:
    if "@" in ref:
        name, ver = ref.split("@", 1)
        if not name or not ver:
            raise invalid_input(_("benchmark reference {ref!r} is malformed: write <name> or <name>@<version>").format(ref=ref))
        return name, ver
    return ref, None


def gate_labels() -> dict[str, str]:
    """What a person reads for the 4 quality gates (never the raw gate names), in the order they run."""
    return {"static": _("Format"), "sandbox": _("Runs in sandbox"), "rollout": _("Model trials"), "agent": _("AI review")}


def status_labels() -> dict[str, str]:
    return {"passed": _("passed"), "failed": _("failed"), "running": _("checking"), "pending": _("pending"), "error": _("error"), "waived": _("waived")}


def badge_for(version: dict[str, Any]) -> str:
    if version.get("verified"):
        return _("every task passed")
    states = {gate.get("state") for gate in (version.get("gates") or {}).values()}
    if states.intersection({"failed", "error"}):
        return _("needs work")
    if "running" in states:
        return _("checking")
    if "waived" in states:
        return _("has waivers")
    return _("not checked yet")


def check_matrix(matrix: dict[str, Any]) -> tuple[list[str], Table]:
    """A version's checks: its badge, each gate's tally and the trial means, then a row per task."""
    tag = matrix.get("version_tag") or f"v{matrix.get('version')}"
    lines = [_("Benchmark {name}@{tag}  [{badge}]").format(name=matrix["benchmark"], tag=tag, badge=badge_for(matrix))]
    labels, statuses = gate_labels(), status_labels()
    gates = matrix.get("gates") or {}
    gate_parts = []
    for key, label in labels.items():
        g = gates.get(key) or {}
        gate_parts.append(f"{label} {g.get('passed', 0)}/{g.get('total', 0)} ({statuses.get(g.get('state', 'pending'), g.get('state', ''))})")
    lines.append(_("Checks: {gates}").format(gates=_(" | ").join(gate_parts)))
    means = matrix.get("rollout_means") or {}
    if means.get("strong") is not None and means.get("weak") is not None:
        strong, weak = (f"{means[key] * 100:.1f}" for key in ("strong", "weak"))
        if means.get("target") is not None:
            lines.append(_("Trial mean scores: target {target} · strong model {strong} · weak model {weak}").format(
                target=f"{means['target'] * 100:.1f}", strong=strong, weak=weak))
        else:
            lines.append(_("Trial mean scores: strong model {strong} · weak model {weak}").format(strong=strong, weak=weak))
    rows = []
    for task in matrix.get("tasks") or []:
        checks = task.get("checks") or {}
        cells = []
        for key in labels:
            check = checks.get(key) or {}
            status = statuses.get(check.get("status", "pending"), "?")
            cells.append(_("{status} (reused)").format(status=status) if check.get("reused_from") else status)
        rows.append([task["task_id"], task["split"], *cells])
    table = Table(headers=[_("Task"), _("Split"), *labels.values()], rows=rows)
    return lines, table


def _splits(version: dict[str, Any]) -> str:
    """"train 4 · dev 2 · test 2*": each split's tasks, a held-out split marked *."""
    holdout = set(version.get("holdout") or [])
    return " · ".join(f"{split} {count}{'*' if split in holdout else ''}" for split, count in (version.get("splits") or {}).items())


async def versions_command(context: Context, args: argparse.Namespace) -> Result:
    if args.name is None:
        return await uploaded_command(context, args)
    async with context.client() as client:
        data = await client.get("/v1/benchmarks/{name}/versions", path={"name": args.name})
    items = data.get("versions") or []
    head = ngettext("Benchmark {name} has {count} version:", "Benchmark {name} has {count} versions:", len(items)).format(name=args.name, count=len(items))
    rows = [[item.get("version_tag") or f"v{item.get('version')}", badge_for(item), str(item.get("task_count", 0)), _splits(item), item.get("runtime") or "",
             text.when(item.get("created_at")), item.get("commit_message") or ""] for item in items]
    held = any(item.get("holdout") for item in items)
    table = Table(headers=[_("Version"), _("Quality"), _("Tasks"), _("Splits"), _("Runtime"), _("Created"), _("What changed")], rows=rows, right=frozenset({2}),
                  notes=[_("* {note}").format(note=text.held_out_note())] if held else [])
    return Result(data=data, lines=[head], table=table, brief=f"{args.name} ({len(items)} versions)")


async def diff_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        data = await client.get("/v1/benchmarks/{name}/diff", path={"name": args.name}, query={"from": args.from_version, "to": args.to_version})
    s = data.get("summary") or {}
    lines = [
        _("Benchmark {name}: {from_tag} → {to_tag}").format(name=args.name, from_tag=data["from"]["version_tag"], to_tag=data["to"]["version_tag"]),
        _("Tasks: {added} added · {modified} changed · {removed} removed · {unchanged} unchanged").format(
            added=s.get("added", 0), modified=s.get("modified", 0), removed=s.get("removed", 0), unchanged=s.get("unchanged", 0)),
    ]
    if data.get("truncated_tasks"):
        lines.append(_("The detailed differences show only some of the tasks."))
    for task in data.get("tasks") or []:
        lines.append(f"  [{task['status']}] {task['task_id']} (+{task['additions']}/-{task['deletions']})")
        for f in task.get("files") or []:
            detail = _("some differences left out") if f.get("truncated") else _("binary file") if f.get("binary") else f"+{f['additions']}/-{f['deletions']}"
            lines.append(f"      {f['status']} {f['path']} ({detail})")
    return Result(data=data, lines=lines, brief=f"{data['from']['version_tag']}..{data['to']['version_tag']}")


async def checks_command(context: Context, args: argparse.Namespace) -> Result:
    name, version = parse_benchmark_ref(args.target)
    ver = version or "latest"
    async with context.client() as client:
        data = await client.get("/v1/benchmarks/{name}/versions/{version}/checks", path={"name": name, "version": ver})
    lines, table = check_matrix(data)
    return Result(data=data, lines=lines, table=table, brief=f"{name}@{data.get('version_tag', ver)}")

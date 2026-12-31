"""se benchmark push NAME: the table of a task becomes a benchmark that can be run."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import shutil
import tempfile
import time
from pathlib import Path

import httpx

from superevolve_sdk import ApiConnectionError, ApiError, Client, models

from ..comparison import directory, versions
from ..comparison_answers import sync
from ..comparison_benchmark import Built, build
from ..comparison_rubrics import rubrics
from ..comparison_store import AT_ONCE, bring_together
from ..comparison_tasks import task_views
from ..comparison_workflow import save_workflow, workflow
from ..context import Context, pack
from ..errors import UNAVAILABLE, USAGE, CliError, invalid_input
from ..i18n import _, ngettext, spoken
from ..output import Result
from ..static_check import check_benchmark_static
from .check import run_check
from .datasets import push_command
from .table import signed_in


async def _environment(client: Client) -> str | None:
    """The prepared environment most agents can answer in: a task without one is for the platform's own agent only."""
    try:
        listed = (await client.get("/v1/environments", model=models.EnvironmentCatalog)).environments
    except (ApiError, ApiConnectionError):
        return None
    return max(listed, key=lambda one: len(one.drivers)).ref if listed else None


def _left(built: Built) -> list[str]:
    return [f"  {one['case']}: {one['reason']}" for one in built.left_out]


async def push_table(context: Context, args: argparse.Namespace) -> Result:
    root, task = directory(context.home), args.directory
    place = signed_in(context)
    if not place:
        raise invalid_input(_("Run se login first: a benchmark is kept in your workspace"))
    if await asyncio.to_thread(bring_together, root, task, place, most=AT_ONCE) is False:
        raise CliError("unavailable", _("The workspace could not be reached, so the latest ratings are not known. Run this again."), UNAVAILABLE)
    async with context.client() as client:
        environment = await _environment(client)

    def asked() -> dict[str, dict]:
        with httpx.Client(timeout=30.0) as plain:
            sync(root, task, place, plain)
            return rubrics(place, task, plain)
    try:
        written = await asyncio.to_thread(asked)
    except (httpx.HTTPError, ValueError, KeyError) as error:
        raise CliError("unavailable", _("SuperEval's criteria could not be read. Run this again."), UNAVAILABLE) from error
    with tempfile.TemporaryDirectory(prefix="se-benchmark-") as scratch:
        into = Path(scratch) / task
        into.mkdir()
        built = build(root, task, written, into, language=spoken().split("-")[0].split("_")[0], environment=environment)
        told = {"task_id": task, "tasks": built.tasks, "left_out": built.left_out, "own_grading": built.own_grading}
        if not built.tasks:
            raise CliError("invalid_input", "\n".join([_("No question of {task} is ready: rate its expected answers good, then run se benchmark criteria {task}").format(task=task), *_left(built)]), USAGE, extra=told)
        report = check_benchmark_static(into)
        if not report.passed:
            wrong = [{"case": one.task_id, "problems": [str(each) for each in one.errors]} for one in report.tasks if one.errors]
            raise CliError("invalid_input", "\n".join([_("Nothing was uploaded: these tasks do not hold together"), *(f"  {one['case']}: {'; '.join(one['problems'])}" for one in wrong)]), USAGE, extra={**told, "problems": wrong})
        # Every question of the table is run and read together, unless it is said to be for something else: the service would hide a part.
        result = await push_command(context, argparse.Namespace(**{**vars(args), "directory": str(into), "name": task, "purpose": args.purpose or "comparison"}))
        result.data.update(told)
        if built.left_out:
            result.lines += [ngettext("{count} question was left out:", "{count} questions were left out:", len(built.left_out)).format(count=len(built.left_out)), *_left(built)]
        if result.exit_code or args.dry_run:
            return result
        version = result.data["upload"]["result"]
        _stands(root, task, f"{task}@{version.get('version_tag') or 'v' + str(version['version'])}")
        if not result.data["upload"].get("already_registered"):
            await _try(context, into, built, result)
    await asyncio.to_thread(bring_together, root, task, place, most=AT_ONCE)
    return result


def _stands(root: Path, task: str, benchmark: str) -> None:
    """The table says which benchmark it became."""
    views = task_views(versions(root), task)
    plan = workflow(root, task, views)
    if plan and plan.get("questions"):
        save_workflow(root, task, {**{key: value for key, value in plan.items() if key not in ("revision", "revisions")}, "benchmark": benchmark}, views)


async def _try(context: Context, into: Path, built: Built, result: Result) -> None:
    """Start the cloud's check of what may not run, and leave it to go on by itself: the benchmark is kept either way."""
    with tempfile.TemporaryDirectory(prefix="se-sample-") as scratch:
        for case in built.sample:
            shutil.copytree(into / case, Path(scratch) / case)
        package = pack(Path(scratch))
        try:
            async with context.client() as client:
                started = await run_check(context, client, package, len(built.sample), None, f"{into.name}-{time.time_ns()}", wait=False)
        except CliError as error:
            result.data["check"] = {"started": False, "reason": error.message}
            result.lines.append(_("The check in the cloud did not start: {reason}").format(reason=error.message))
            return
        finally:
            with contextlib.suppress(OSError):
                shutil.rmtree(package.parent)
    result.data["check"] = {"started": True, "check_id": started.check_id, "tasks": built.sample}
    result.lines.append(_("Checking {count} of {total} tasks in the cloud, in the background: se benchmark check sandbox --check-id {id}").format(count=len(built.sample), total=len(built.tasks), id=started.check_id))

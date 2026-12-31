"""The versions an evolution kept, as columns of the table their benchmark was made from. A version is one more evaluation of
the same questions: the engine says which, and the evaluation service has what it answered."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from superevolve_sdk import ApiConnectionError, ApiError, Client, models

from ..comparison import directory, versions
from ..comparison_skill import remember
from ..comparison_store import AT_ONCE, bring_together
from ..comparison_tasks import task_views
from ..context import Context
from ..errors import REFUSED, CliError
from ..i18n import _
from ..output import Result
from .evolve import HELD_OUT
from .table_runs import Seen, _shown, _table_of, add_column, fill, readable


async def kept(client: Client, scenario: str) -> tuple[str, list[tuple[int, str]]]:
    """What the scenario is called, and each scored version with the evaluation it was kept by, oldest first."""
    path = {"scenario_id": scenario}
    named, lineage, jobs = await asyncio.gather(
        client.get("/v1/scenarios/{scenario_id}", engine="molt", path=path, model=models.Scenario),
        client.get("/v1/scenarios/{scenario_id}/lineage", engine="molt", path=path, model=models.ScenarioLineage),
        client.get("/v1/scenarios/{scenario_id}/eval-jobs", engine="molt", path=path, model=models.ListScenarioEvalJobsResponse200))
    runs: dict[str, str] = {}
    # A version may be evaluated again later; the first time is what it was kept by.
    for job in sorted(jobs.eval_jobs, key=lambda one: str(one.created_at)):
        if isinstance(job.candidate_id, str) and job.state == "succeeded" and job.split != HELD_OUT and not job.task_ids:
            runs.setdefault(job.candidate_id, job.external_job_id)
    found = [(one.commit_number, runs[one.candidate_id]) for one in lineage.snapshots
             if isinstance(one.commit_number, int) and isinstance(one.candidate_id, str) and one.candidate_id in runs]
    return named.name, sorted(found)


async def fill_versions(context: Context, scenario: str, place: dict[str, str]) -> Result:
    root = directory(context.home)
    with tempfile.TemporaryDirectory(prefix="se-versions-") as scratch:
        async with context.client() as client:
            name, found = await kept(client, scenario)
            if not found:
                raise CliError("nothing_kept", _("Scenario {scenario} has no scored version yet").format(scenario=scenario), REFUSED)
            runs = {run.eval_run_id: run for run in await asyncio.gather(*(readable(client, one) for _number, one in found))}
            newest = runs[found[-1][1]]
            # Versions scored on an earlier version of the benchmark answered other questions.
            ids = [one for _number, one in found if (runs[one].benchmark, runs[one].version) == (newest.benchmark, newest.version)]
            for number, one in found:
                if isinstance(candidate := runs[one].harness, str):
                    remember(root, candidate, _("{name} version {number}").format(name=name, number=number))
            task, added = _table_of(root, newest), None
            if task is not None:
                if place:
                    await asyncio.to_thread(bring_together, root, task, place, most=AT_ONCE)
                there = {run["id"] for view in task_views(versions(root), task) for run in view.get("runs") or []}
                # The newest is read again when all are there, so that the table opens with it.
                for one in [one for one in ids if one not in there] or ids[-1:]:
                    added = await add_column(context, client, root, task, runs[one], Path(scratch)) or added
            if task is None or added is None:
                # No table asks these questions: the versions make one of their own, each beside the first.
                seen = Seen(Path(scratch))
                for pair in [[ids[0], one] for one in ids[1:]] or [ids]:
                    done = await fill(client, root, pair, seen, None, None, None, context.out.progress, judged=False)
                    task, added = done.task, (done.page, done.view, done.rows)
    return _shown(context, root, task, ids, added, place)


async def show_versions(context: Context, scenario: str, result: Result) -> None:
    """The versions in their table once a run ended. The run is over and paid for whether that works or not."""
    from .table import signed_in
    try:
        shown = await fill_versions(context, scenario, signed_in(context))
    except (CliError, ApiError, ApiConnectionError, OSError) as error:
        if not isinstance(error, CliError) or error.code != "nothing_kept":
            result.data["table_error"] = str(error)
            result.lines.append(_("Its table could not be filled: {reason}. To try again: se eval table {run}").format(reason=error, run=scenario))
        return
    result.data["table"] = shown.data
    result.lines += shown.lines

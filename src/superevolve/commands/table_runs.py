"""se eval table RUN: the table of one or two evaluations, filled with all the platform keeps of them."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from superevolve_sdk import ApiError, Client, download_dataset, models

from .. import side_panel
from ..comparison import BLANK, directory, identity, save, snapshot
from ..comparison_check import look, settle, to_check
from ..comparison_evals import (
    about_task,
    delivered,
    hand_over,
    heading,
    judged,
    points,
    said,
    said_in,
    solved,
    wanted,
)
from ..comparison_outputs import attach_files, count, derive
from ..comparison_store import bring_together
from ..comparison_tasks import link_task, validate_task
from ..context import Context
from ..draft import _text
from ..errors import REFUSED, CliError, invalid_input
from ..i18n import _
from ..output import Result
from .datasets import _unpack
from .files import read_file, trials_of

AT_ONCE = 8


class Reader:
    """Reads the files of trials, a few at a time, into a directory of its own."""

    def __init__(self, client: Client, into: Path) -> None:
        self.client, self.into, self.room = client, into, asyncio.Semaphore(AT_ONCE)

    async def file(self, run: str, trial: str, path: str) -> bytes:
        async with self.room:
            return await read_file(self.client, run, trial, path)

    async def trial(self, run: str, trial: models.EvalTrial, *, texts: bool = True) -> dict[str, Any]:
        found: dict[str, Any] = {"texts": {}, "files": [], "left_out": 0}
        if not trial.artifacts_readable:
            return found
        try:
            async with self.room:
                listing = await self.client.get("/v1/eval-runs/{run_id}/trials/{trial_id}/artifacts", path={"run_id": run, "trial_id": trial.trial_id},
                                                model=models.ListEvalTrialArtifactsResponse200)
        except ApiError as error:
            if error.code not in ("trial_not_found", "artifacts_not_ready"):
                raise
            return found
        listed = [(item.path, item.size) for item in listing.files]
        chosen, found["left_out"] = delivered(listed)
        read = wanted(listed) if texts else []
        bodies = await asyncio.gather(*(self.file(run, trial.trial_id, path) for path in [*read, *(path for path, _name in chosen)]))
        found["texts"] = {path: body.decode("utf-8", errors="replace") for path, body in zip(read, bodies, strict=False)}
        for (_path, name), body in zip(chosen, bodies[len(read):], strict=True):
            place = self.into / hashlib.sha256(body).hexdigest()
            place.write_bytes(body)
            found["files"].append({"path": str(place), "name": name})
        return found


def best(trials: list[models.EvalTrial]) -> dict[str, models.EvalTrial]:
    """The trial shown of each task, as the page of a run picks it: the highest scored, else the last."""
    shown: dict[str, tuple[float, models.EvalTrial]] = {}
    for trial in trials:
        score = points(rewards_of(trial))
        rank = -1.0 if score is None else score
        if trial.task not in shown or rank >= shown[trial.task][0]:
            shown[trial.task] = (rank, trial)
    return {task: trial for task, (_rank, trial) in shown.items()}


def rewards_of(trial: models.EvalTrial) -> dict[str, Any] | None:
    return trial.rewards.additional_properties if trial.has_valid_reward and isinstance(trial.rewards, models.EvalTrialRewardsType0) else None


async def readable(client: Client, run_id: str) -> models.EvalRun:
    run = await client.get("/v1/eval-runs/{run_id}", path={"run_id": run_id}, model=models.EvalRun)
    if run.holdout:
        raise CliError("held_out", _("run {run} is of a held-out split: only its total can be read").format(run=run_id), REFUSED)
    return run


def over(run: models.EvalRun, trial: models.EvalTrial) -> bool:
    return run.settled or isinstance(trial.finished_at, str)


async def packages(client: Client, run: models.EvalRun, into: Path) -> dict[str, Path]:
    """The tasks as they were in the version evaluated. A benchmark of the platform's does not give its tasks out."""
    try:
        await download_dataset(client, run.benchmark, into / "dataset.tar.gz", version=run.version)
    except ApiError as error:
        if error.code in ("unauthorized", "forbidden_workspace"):
            raise
        return {}
    _unpack(into / "dataset.tar.gz", into / "tasks", run.benchmark)
    return {path.parent.name: path.parent for path in (into / "tasks").glob("*/task.toml")}


async def solutions(client: Client, run: models.EvalRun, cases: list[str]) -> dict[str, tuple[str, models.EvalTrial]]:
    """The run of the reference solution of each task: one started on this version, or the one that checked the task."""
    found: dict[str, tuple[str, models.EvalTrial]] = {}

    async def look(run_id: str) -> None:
        try:
            trials = best(await trials_of(client, run_id))
        except ApiError:
            return  # Without it the solution's own files are looked at.
        for case in cases:
            if case not in found and case in trials and points(rewards_of(trials[case])):
                found[case] = (run_id, trials[case])

    listed = await client.get("/v1/eval-runs", query={"limit": 100}, model=models.ListEvalRunsResponse200)
    for one in listed.eval_runs:
        if len(found) < len(cases) and one.type_ == "oracle" and one.settled and (one.benchmark, one.version) == (run.benchmark, run.version):
            await look(one.eval_run_id)
    if len(found) == len(cases):
        return found
    try:
        matrix = await client.get("/v1/benchmarks/{name}/versions/{version}/checks", path={"name": run.benchmark, "version": str(run.version)}, model=models.BenchmarkCheckMatrix)
        checks = {task.checks.sandbox.check_id for task in matrix.tasks if task.task_id in cases and task.task_id not in found}
        for check_id in sorted(one for one in checks if isinstance(one, str)):
            check = await client.get("/v1/checks/{check_id}", path={"check_id": check_id}, model=models.Check)
            if isinstance(check.oracle_run_id, str):
                await look(check.oracle_run_id)
    except ApiError:
        pass
    return found


BRANDS = {"deepseek": "DeepSeek", "gpt": "GPT", "glm": "GLM", "minimax": "MiniMax"}
DRIVERS = {"dsh": "DSH", "claude": "Claude Code", "codex": "Codex", "cursor": "Cursor", "opencode": "OpenCode"}


def model_name(model: str) -> str:
    """A model's id as it is written: deepseek-v4-1-flash is DeepSeek V4.1 Flash."""
    plain = re.sub(r"(?<=\d)-(?=\d{1,2}(?:-|$))", ".", model.rsplit("/", 1)[-1])
    said = " ".join(BRANDS.get(part.lower()) or (part.upper() if re.fullmatch(r"[vV]\d.*|\d+(?:\.\d+)?[bBkK]", part) else part[:1].upper() + part[1:]) for part in plain.split("-") if part)
    return re.sub(r"^GPT (?=\d)", "GPT-", said)


def driver_name(agent: str) -> str:
    return DRIVERS.get(agent.lower().removesuffix("-code"), agent)


def make(run: models.EvalRun) -> dict[str, str]:
    """What produced the answers of a run, a part at a time, for the head of its column."""
    if run.type_ in ("oracle", "nop"):  # Neither has components or a model, and the head says so.
        return {"prompt": _("None"), "model": _("None"), "harness": _("Reference solution") if run.type_ == "oracle" else _("No work done")}
    return {"prompt": run.harness if isinstance(run.harness, str) and run.harness.strip() else _("Default components"),
            **({"model": model_name(run.model)} if isinstance(run.model, str) and run.model.strip() else {}), "harness": driver_name(run.agent)}


def names(runs: list[models.EvalRun]) -> list[str]:
    """Each run by what tells it from the other."""
    def kind(run: models.EvalRun) -> str:
        return {"oracle": _("Reference solution"), "nop": _("No work done")}.get(run.type_, "")
    ways = [[kind(run) or (model_name(run.model) if isinstance(run.model, str) else run.agent) for run in runs], [kind(run) or run.agent for run in runs],
            [run.harness if isinstance(run.harness, str) else run.agent for run in runs]]
    return next((way for way in ways if len(set(way)) == len(way)), [_("Run {number}").format(number=at) for at in range(1, len(runs) + 1)])


def about(run: models.EvalRun) -> str:
    parts = [_("driver {driver}").format(driver=driver_name(run.agent))]
    if isinstance(run.model, str):
        parts.append(_("model {model}").format(model=model_name(run.model)))
    if isinstance(run.harness, str):
        parts.append(_("agent {agent}").format(agent=run.harness))
    return _(", ").join(parts)


def cell(trial: models.EvalTrial | None, left: dict[str, Any], reply: str, scores: list[dict] | None) -> dict[str, Any]:
    if trial is None:
        return {"files": []}
    rewards, error = rewards_of(trial), trial.error_type if isinstance(trial.error_type, str) else None
    score = points(rewards)
    note = _("The score the evaluation gave")
    if error:
        note = _("The run timed out") if "Timeout" in error else _("The run failed: {error}").format(error=error)
    elif score is None:
        note = _("The judge gave {reward}, which is not a share of the marks").format(reward=json.dumps(rewards)) if rewards else _("The evaluation gave no score")
    return {**({"files": left["files"]} if left["files"] or not reply else {}), "reply": reply, "note": note, **({} if score is None else {"score": score, **({"scores": scores} if scores else {})})}


@dataclass
class Filled:
    """The table of one or two runs as far as they are."""

    page: str
    view: str
    task: str
    rows: int
    ended: bool
    tasks_read: bool
    left_out: dict[str, int]
    unread: dict[str, dict]


@dataclass
class Seen:
    """What was read before of runs still going: their tasks do not change, nor does a trial that is over."""

    into: Path
    tasks: dict[str, Path] | None = None
    trials: dict[str, dict[str, Any]] = field(default_factory=dict)


async def fill(client: Client, root: Path, ids: list[str], seen: Seen, task: str | None = None, title: str | None = None,
               labels: list[str] | None = None, progress: Callable[[str], None] = lambda _line: None) -> Filled:
    """Puts what the runs left so far in their table. The table is known by its questions and runs, so it is the same one
    from the first trial to the last: replies are kept beside it with the files."""
    into = seen.into
    runs = list(await asyncio.gather(*(readable(client, one) for one in ids)))
    if len({(run.benchmark, run.version) for run in runs}) != 1:
        raise invalid_input(_("The two runs are not of the same version of a benchmark"))
    tried = [best([one for one in trials if over(run, one)]) for run, trials in zip(runs, await asyncio.gather(*(trials_of(client, one) for one in ids)), strict=True)]
    cases = sorted(set().union(*tried, *(run.task_ids for run in runs if isinstance(run.task_ids, list))))
    if not cases:
        raise invalid_input(_("The runs have no trials"))
    progress(_("Reading what {count} tasks left").format(count=len(cases)))
    if seen.tasks is None:
        seen.tasks = await packages(client, runs[0], into)
    tasks, right = seen.tasks, await solutions(client, runs[0], cases)
    reader = Reader(client, into)

    async def once(run: str, trial: models.EvalTrial, texts: bool = True) -> dict[str, Any]:
        key = f"{run}/{trial.trial_id}{'' if texts else '/files'}"
        if key not in seen.trials:
            found = await reader.trial(run, trial, texts=texts)
            if not found["texts"] and not found["files"] and not all(one.settled for one in runs):
                return found  # Its files may still be on their way.
            seen.trials[key] = found
        return seen.trials[key]

    left = [dict(zip(trials, await asyncio.gather(*(once(one, trial) for trial in trials.values())), strict=True)) for one, trials in zip(ids, tried, strict=True)]
    answers = dict(zip(right, await asyncio.gather(*(once(one, trial, texts=False) for one, trial in right.values())), strict=True))
    words = {"passed": _("Passed"), "failed": _("Not passed"), "partly": _("Partly met"), "missing": _("The judge left nothing on this one"), "negated": _("Must not be so: {item}")}
    rows, given = [], []
    nothing: dict[str, Any] = {"texts": {}, "files": [], "left_out": 0}
    for number, case in enumerate(cases, 1):
        told, sides = about_task(tasks.get(case)), [one.get(case, nothing) for one in left]
        spoken = [said(one["texts"]) for one in sides]
        asked = told.get("task") or next((prompt for prompt, _reply in spoken if prompt), "")
        criteria, scores = judged(tasks.get(case), [(one["texts"], points(rewards_of(trials[case])) if case in trials else None)
                                                    for one, trials in zip(sides, tried, strict=True)], words)
        row: dict[str, Any] = {"case": case}
        if asked:
            (into / f"{number}.task.md").write_text(asked, encoding="utf-8")
            row["task"] = str(into / f"{number}.task.md")
        if asked and (name := told.get("title") or heading(asked)):
            row["name"] = name
        if "type" in told:
            row["type"] = told["type"]
        if criteria:
            row["criteria"] = criteria
        standard = answers.get(case, nothing)["files"]
        for at, one in enumerate(solved(tasks.get(case)) if not standard else ()):
            place_at = Path(one.get("file") or into / f"{number}.{at}.answer")
            if "text" in one:
                place_at.write_text(one["text"], encoding="utf-8")
            standard = [*standard, {"path": str(place_at), "name": one["path"]}]
        words_of = said_in(standard[0]["name"], text) if len(standard) == 1 and (text := _text(Path(standard[0]["path"]))) is not None else None
        if standard and words_of != "":
            row["standard"] = {"files": [], "reply": words_of} if words_of else {"files": standard}
        for side, trials, one, (_prompt, reply), marks in zip(("before", "after"), tried, sides, spoken, scores, strict=False):
            row[side] = cell(trials.get(case), one, reply, marks)
        if len(ids) == 1:
            row["after"] = {"files": []}
        given.append(row)
        first = next((line.strip("# ").strip() for line in told.get("task", "").splitlines() if line.strip("# ").strip()), case)
        rows.append({"original": told.get("title") or first, **({"group": told["type"]} if "type" in told else {}),
                     "before": BLANK, "after": BLANK})
    # A run is known by its tasks too: the same one beside another run may show fewer or more of them.
    mark = hashlib.sha256(json.dumps(["kept beside", cases]).encode()).hexdigest()[:8]
    columns = [{"id": f"{run.eval_run_id}-{mark}", "name": name, "about": about(run), **({"make": made} if (made := make(run)) else {})} for run, name in zip(runs, labels or names(runs), strict=True)]
    if len(ids) == 1:
        columns.append({"id": f"next-{ids[0]}-{mark}", "name": _("Next run"), "about": _("Yet to run")})
    page, total = snapshot({"title": title or runs[0].benchmark, "columns": [_("Assignment"), *(one["name"] for one in columns)], "rows": rows,
                            "case_ids": cases, "runs": [{"id": one["id"]} for one in columns]})
    task = task or re.sub(r"[^a-z0-9_-]+", "-", f"{runs[0].benchmark}-v{runs[0].version}".lower()).strip("-_")
    save(root, page, task=task)
    link_task(root, page, task, title or runs[0].benchmark)
    view = identity(page)
    attach_files(root, view, {"rows": derive(root, view, given), "runs": columns}, into)
    kept = root / "judges" / view
    shutil.rmtree(kept, ignore_errors=True)
    unread = {}
    for case, missing in look(root, view)[0].items():
        place_of = kept / str(cases.index(case) + 1)
        there = hand_over(tasks.get(case), {side: one.get(case, nothing)["texts"] for side, one in zip(("before", "after"), left, strict=False)}, place_of)
        # A standard answer may be nowhere to be found; what is judged always is somewhere.
        if there:
            unread[case] = {"lacks": missing, "folder": str(place_of), "has": there}
    extra = {case: more for case in cases if (more := sum(one.get(case, nothing)["left_out"] for one in left))}
    return Filled(page, view, task, total, all(run.settled for run in runs), bool(tasks), extra, unread)


async def fill_table(context: Context, ids: list[str], task: str | None, title: str | None, labels: list[str] | None, place: dict[str, str]) -> Result:
    if len(ids) > 2 or len(set(ids)) != len(ids):
        raise invalid_input(_("Give one run, or two different ones"))
    if labels and len(ids) != 2:
        raise invalid_input(_("--labels names two evaluation runs"))
    if task is not None:
        validate_task(task)
    root = directory(context.home)
    with tempfile.TemporaryDirectory(prefix="se-runs-") as scratch:
        async with context.client() as client:
            done = await fill(client, root, ids, Seen(Path(scratch)), task, title, labels, context.out.progress)
    view = done.view
    counted = count(root, view, done.rows)
    result = Result(data={"rows": done.rows, "local": True, "task_id": done.task, "view_id": view, "eval_run_ids": ids, "files": counted,
                          **({"more_files": done.left_out} if done.left_out else {}), **({"to_read": done.unread} if done.unread else {}), **to_check(root, view), **settle(root, view),
                          **({} if done.tasks_read else {"tasks_read": False}), **({} if done.ended else {"running": True})}, brief=str(done.rows))
    if place and await asyncio.to_thread(bring_together, root, done.task, place) is False:
        result.data["workspace_reached"] = False
    side_panel.hand_over(context, result, done.page, place=place)
    return result

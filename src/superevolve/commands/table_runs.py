"""se table show RUN: the table of one or two evaluations, filled with all the platform keeps of them. What a task asks,
its answer, what is judged and what a run left are read by the evaluation service, row by row, as the site shows them."""

from __future__ import annotations

import asyncio
import getpass
import hashlib
import json
import re
import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from superevolve_sdk import (
    ApiConnectionError,
    ApiError,
    Client,
    download_dataset,
    models,
)

from .. import side_panel
from ..comparison import BLANK, directory, identity, save, snapshot, versions
from ..comparison_answered import answered, newest
from ..comparison_check import look, settle, to_check
from ..comparison_outputs import attach_files, count, derive
from ..comparison_skill import sent
from ..comparison_store import AT_ONCE as TASKS_AT_ONCE
from ..comparison_store import bring_together
from ..comparison_tasks import TASK, has_table, link_task, task_views, validate_task
from ..comparison_work import look as only_look
from ..comparison_work import looks_at
from ..comparison_workflow import workflow
from ..context import Context
from ..errors import REFUSED, CliError, invalid_input
from ..i18n import _
from ..make_names import driver_name, model_name
from ..output import Result
from .datasets import _unpack
from .files import read_file, trials_of

TRIES = 3
AT_ONCE = 8
ROWS = 10  # As many rows as are asked for at once; the service takes twenty.
FILES = 10  # As many files as a cell takes: a run may leave its whole working directory.
FILE_BYTES = 64 << 20
JUDGED_BYTES = 1 << 20
TELLING = re.compile(r"(?:steps/[^/]+/)?(?:agent/trajectory\.json|verifier/.+\.(?:json|txt))")


def points(rewards: Any) -> float | None:
    """The reward as 0 to 100; None for one that counts something else, which is not a share of the marks."""
    if not isinstance(rewards, dict) or not rewards:
        return None
    value = rewards["reward"] if "reward" in rewards else next(iter(rewards.values())) if len(rewards) == 1 else None
    return round(value * 100, 2) if isinstance(value, (int, float)) and 0 <= value <= 1 else None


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
    for left in range(TRIES - 1, -1, -1):
        try:
            await download_dataset(client, run.benchmark, into / "dataset.tar.gz", version=run.version)
            break
        except ApiConnectionError:  # A large one may be cut off on its way.
            if not left:
                raise
        except ApiError as error:
            if error.code in ("unauthorized", "forbidden_workspace"):
                raise
            return {}
    _unpack(into / "dataset.tar.gz", into / "tasks", run.benchmark)
    return {path.parent.name: path.parent for path in (into / "tasks").glob("*/task.toml")}


class Reader:
    """Reads what the table shows, a few things at a time, and keeps its files in a directory of its own."""

    def __init__(self, client: Client, runs: list[models.EvalRun], seen: Seen) -> None:
        self.client, self.runs, self.seen, self.room, self.opening = client, runs, seen, asyncio.Semaphore(AT_ONCE), asyncio.Lock()

    async def tasks(self) -> dict[str, Path]:
        """The packages of the tasks, for what is in no row: read once, and only when something asks for them."""
        async with self.opening:
            if self.seen.tasks is None:
                self.seen.tasks = await packages(self.client, self.runs[0], self.seen.into)
        return self.seen.tasks

    async def rows(self, cases: list[str]) -> dict[str, dict[str, Any]]:
        """Each row as the service reads it. A run set against another comes second, and stands on the right."""
        first, last = self.runs[0].eval_run_id, self.runs[-1].eval_run_id

        async def some(part: list[str]) -> list[dict[str, Any]]:
            async with self.room:
                answer = await self.client.get("/v1/eval-runs/{run_id}/rows", path={"run_id": last}, query={"tasks": ",".join(part), **({"against": first} if first != last else {})})
            return answer["rows"]
        return {row["task_id"]: row for part in await asyncio.gather(*(some(cases[at:at + ROWS]) for at in range(0, len(cases), ROWS))) for row in part}

    async def file(self, one: dict[str, Any], of: dict[str, Any], case: str) -> dict[str, str] | None:
        """A file of a row where the table takes it from: its words when they are all there, else what is kept of it."""
        if one["text"] is not None and not one["cut"]:
            body = one["text"].encode()
        elif of["trial_id"] is not None:
            async with self.room:
                body = await read_file(self.client, of["eval_run_id"], of["trial_id"], one["path"])
        elif (task := (await self.tasks()).get(case)) is not None and (task / one["path"]).is_file():
            return {"path": str(task / one["path"]), "name": one["name"]}
        else:
            return None
        place = self.seen.into / hashlib.sha256(body).hexdigest()
        place.write_bytes(body)
        return {"path": str(place), "name": one["name"]}

    async def files(self, of: dict[str, Any], case: str) -> tuple[list[dict[str, str]], int]:
        """The files of an answer, what shows most first, and how many were left out."""
        chosen = [one for one in of["files"] if one["size"] <= FILE_BYTES][:FILES]
        found = [one for one in await asyncio.gather(*(self.file(one, of, case) for one in chosen)) if one]
        return found, of["files_total"] - len(found)

    async def judge(self, run: str, trial: str) -> dict[str, bytes]:
        """What tells how a trial went, as it was written, for whoever reads a verdict the service does not."""
        if trial not in self.seen.judges:
            async with self.room:
                listing = await self.client.get("/v1/eval-runs/{run_id}/trials/{trial_id}/artifacts", path={"run_id": run, "trial_id": trial}, model=models.ListEvalTrialArtifactsResponse200)
            paths = [one.path for one in listing.files if TELLING.fullmatch(one.path) and ".." not in one.path.split("/") and (one.size <= JUDGED_BYTES or one.path.endswith("agent/trajectory.json"))]

            async def body(path: str) -> bytes:
                async with self.room:
                    return await read_file(self.client, run, trial, path)
            self.seen.judges[trial] = dict(zip(paths, await asyncio.gather(*map(body, paths)), strict=True))
        return self.seen.judges[trial]


def hand_over(task: Path | None, judges: dict[str, dict[str, bytes]], into: Path) -> list[str]:
    """All there is on how a task is judged, as it was written, for whoever reads what is not understood: the judge, the
    benchmark's own solution, and what the judge wrote of each run. The names of the folders filled."""
    for part in ("tests", "solution", "steps"):
        for path in sorted((task / part).rglob("*")) if task else ():
            if path.is_file() and not path.is_symlink() and path.stat().st_size <= FILE_BYTES:
                place = into / part / path.relative_to(task / part)
                place.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                shutil.copyfile(path, place)
    for side, written in judges.items():
        for name, body in written.items():
            place = into / side / name
            place.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            place.write_bytes(body)
    return sorted(path.name for path in into.iterdir()) if into.is_dir() else []


def make(run: models.EvalRun, skill: str | None = None) -> dict[str, str]:
    """What produced the answers of a run, a part at a time, for the head of its column."""
    if run.type_ in ("oracle", "nop"):  # Neither has components or a model, and the head says so.
        return {"prompt": _("None"), "model": _("None"), "harness": _("Reference solution") if run.type_ == "oracle" else _("No work done")}
    model = model_name(run.model) if isinstance(run.model, str) and run.model.strip() else ""
    if model and run.model_source == "bridge":
        model = _("{model} (own)").format(model=model)
    return {"prompt": skill or run.harness if isinstance(run.harness, str) and run.harness.strip() else _("Default components"),
            **({"model": model} if model else {}), "harness": driver_name(run.agent)}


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


def cell(trial: models.EvalTrial | None, files: list[dict[str, str]], of: dict[str, Any]) -> dict[str, Any]:
    if trial is None:
        return {"files": []}
    rewards, error, reply = rewards_of(trial), trial.error_type if isinstance(trial.error_type, str) else None, of["reply"]
    score = points(rewards)
    note = _("The score the evaluation gave")
    if error:
        note = _("The run timed out") if "Timeout" in error else _("The run failed: {error}").format(error=error)
    elif of.get("missing"):
        note = _("It did not hand in {files}").format(files=_(", ").join(of["missing"]))
    elif score is None:
        note = _("The judge gave {reward}, which is not a share of the marks").format(reward=json.dumps(rewards)) if rewards else _("The evaluation gave no score")
    scores = [{"score": one["score"], "reason": one["reason"].strip() or reason_of(one["score"])} for one in of["scores"] or []]
    return {**({"files": files} if files or not reply else {}), "reply": reply, **({"data": of["data"]} if of.get("data") else {}), "note": note, **({} if score is None else {"score": score, **({"scores": scores} if scores else {})})}


def reason_of(score: float | None) -> str:
    """What is said of an item whose judge gave no reason."""
    return _("The judge left nothing on this one") if score is None else {100: _("Passed"), 0: _("Not passed")}.get(score, _("Partly met"))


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
    of: str | None = None  # The benchmark of this workspace the runs are of, once looked for; "" for none.
    tasks: dict[str, Path] | None = None
    rows: dict[tuple[str, ...], dict[str, Any]] = field(default_factory=dict)
    judges: dict[str, dict[str, bytes]] = field(default_factory=dict)


async def fill(client: Client, root: Path, ids: list[str], seen: Seen, task: str | None = None, title: str | None = None,
               labels: list[str] | None = None, progress: Callable[[str], None] = lambda _line: None, judged: bool = True, place: dict[str, str] | None = None) -> Filled:
    """Puts what the runs left so far in their table. The table is known by its questions and runs, so it is the same one
    from the first trial to the last: replies are kept beside it with the files."""
    into = seen.into
    runs = list(await asyncio.gather(*(readable(client, one) for one in ids)))
    if len({(run.benchmark, run.version) for run in runs}) != 1:
        raise invalid_input(_("The two runs are not of the same version of a benchmark"))
    ended = all(run.settled for run in runs)
    tried = [{one.trial_id: one for one in trials if over(run, one)} for run, trials in zip(runs, await asyncio.gather(*(trials_of(client, one) for one in ids)), strict=True)]
    cases = sorted({one.task for trials in tried for one in trials.values()}.union(*(run.task_ids for run in runs if isinstance(run.task_ids, list))))
    if not cases:
        raise invalid_input(_("The runs have no trials"))
    progress(_("Reading what {count} tasks left").format(count=len(cases)))
    reader = Reader(client, runs, seen)
    # A row is read again when one more of its trials is over, or while what one left is still on its way.
    marks = {case: (case, *(one.trial_id for trials in tried for one in trials.values() if one.task == case)) for case in cases}
    found = await reader.rows([case for case in cases if marks[case] not in seen.rows])
    for case, one in found.items():
        if ended or all(side["trial_id"] in trials and (side["reply"] or side["files"]) for side, trials in zip(one["runs"], tried, strict=True)):
            seen.rows[marks[case]] = one
    shown = {case: found.get(case) or seen.rows[marks[case]] for case in cases}

    async def filled(number: int, case: str) -> tuple[dict[str, Any], int]:
        one, more = shown[case], 0
        row: dict[str, Any] = {"case": case}
        if one["asked"]:
            (into / f"{number}.task.md").write_text(one["asked"], encoding="utf-8")
            row["task"] = str(into / f"{number}.task.md")
            row |= {"name": one["title"]} if one["title"] else {}
        row |= {"type": one["type"]} if one["type"] else {}
        if one["criteria"]:
            row["criteria"] = [_("Must not be so: {item}").format(item=item["text"]) if item["negated"] else item["text"] for item in one["criteria"]]
        if standard := one["standard"]:
            files, _more = await reader.files(standard, case)
            reply = standard["reply"] or (_("What to hand in (no single answer is the right one)") + "\n\n" + standard["requirement"] if standard["requirement"] else "")
            if files or reply:
                row["standard"] = {"files": files, **({"reply": reply} if reply else {}), **({"data": standard["data"]} if standard.get("data") else {})}
        for side, trials, of in zip(("before", "after"), tried, one["runs"], strict=False):
            trial = trials.get(of["trial_id"])
            files, left_out = await reader.files(of, case) if trial else ([], 0)
            row[side], more = cell(trial, files, of), more + left_out
        return row | ({"after": {"files": []}} if len(ids) == 1 else {}), more

    given, left_out = [], {}
    for case, (row, more) in zip(cases, await asyncio.gather(*(filled(number, case) for number, case in enumerate(cases, 1))), strict=True):
        given.append(row)
        left_out |= {case: more} if more else {}
    rows = [{"original": one["title"] or one["opening"] or case, **({"group": one["type"]} if one["type"] else {}), "before": BLANK, "after": BLANK} for case, one in shown.items()]
    # A run is known by its tasks too: the same one beside another run may show fewer or more of them.
    if task is None and seen.of is None:
        seen.of = await _table_of(root, runs[0], place or {}) or ""
    if own := None if task else seen.of:  # Its questions are there already: what is only looked at makes no second benchmark of them.
        task = f"look-{hashlib.sha256(json.dumps(ids).encode()).hexdigest()[:16]}"
    mark = hashlib.sha256(json.dumps(["looked at" if own else "kept beside", cases]).encode()).hexdigest()[:8]
    columns = [{"id": f"{run.eval_run_id}-{mark}", "name": name, "about": about(run), **({"make": made} if (made := make(run, sent(root, run.harness))) else {})} for run, name in zip(runs, labels or names(runs), strict=True)]
    if len(ids) == 1:
        columns.append({"id": f"next-{ids[0]}-{mark}", "name": _("Next run"), "about": _("Yet to run")})
    page, total = snapshot({"title": title or runs[0].benchmark, "columns": [_("Assignment"), *(one["name"] for one in columns)], "rows": rows,
                            "case_ids": cases, "runs": [{"id": one["id"]} for one in columns]})
    task = task or re.sub(r"[^a-z0-9_-]+", "-", f"{runs[0].benchmark}-v{runs[0].version}".lower()).strip("-_")
    if own:
        only_look(root, task, own)
    elif not task_views(versions(root), task):  # What is in the workspace of it is added to.
        await asyncio.to_thread(bring_together, root, task, place or {}, most=TASKS_AT_ONCE)
    save(root, page, task=task)
    link_task(root, page, task, title or runs[0].benchmark)
    view = identity(page)
    attach_files(root, view, {"rows": derive(root, view, given), "runs": columns}, into)
    kept = Path(tempfile.gettempdir()) / f"superevolve-judges-{getpass.getuser()}" / view  # Read after this command is over.
    shutil.rmtree(kept, ignore_errors=True)

    async def judges(case: str) -> dict[str, dict[str, bytes]]:
        return {side: await reader.judge(of["eval_run_id"], of["trial_id"]) for side, trials, of in zip(("before", "after"), tried, shown[case]["runs"], strict=False)
                if of["trial_id"] in trials and trials[of["trial_id"]].artifacts_readable}

    unread, lacking = {}, look(root, view)[0] if judged else {}  # What judged them comes with the whole package, which may be large.
    for (case, missing), written in zip(lacking.items(), await asyncio.gather(*map(judges, lacking)), strict=True):
        place_of = kept / str(cases.index(case) + 1)
        there = hand_over((await reader.tasks()).get(case), written, place_of)
        # A standard answer may be nowhere to be found; what is judged always is somewhere.
        if there:
            unread[case] = {"lacks": missing, "folder": str(place_of), "has": there}
    return Filled(page, view, task, total, ended, any(one["standard"] is not None for one in shown.values()), left_out, unread)


async def _table_of(root: Path, run: models.EvalRun, place: dict[str, str]) -> str | None:
    """The table this run answered the questions of: the one of its benchmark. Before they were one, a table could name another."""
    if TASK.fullmatch(run.benchmark):
        await asyncio.to_thread(bring_together, root, run.benchmark, place, most=TASKS_AT_ONCE)
    if has_table(root, run.benchmark):
        return run.benchmark
    history = versions(root)
    for task in {view["task_id"] for view in history if view.get("task_id")}:
        named = (workflow(root, task, task_views(history, task)) or {}).get("benchmark")
        if isinstance(named, str) and "@" in named and named.partition("@")[0] == run.benchmark:
            return task
    return None


def runs_in(column: str) -> list[str]:
    """The evaluations a column has its answers from: a split at a time, one agent answers the whole table in several."""
    ids = column.split(":")
    return ids if all(re.fullmatch(r"evr_\w+", one) for one in ids) else []


async def _with_splits(client: Client, source: dict[str, Any], run: models.EvalRun, trials: dict[str, models.EvalTrial]) -> list[tuple[models.EvalRun, dict[str, models.EvalTrial]]]:
    """The run, and those of the column shown now when the same agent answered other questions of the same version in them."""
    def by(one: models.EvalRun) -> tuple[object, ...]:
        return one.benchmark, one.version, one.agent, one.harness, one.model, one.model_source

    found, taken = [(run, trials)], {one.task for one in trials.values()}
    for run_id in runs_in(source["runs"][1]["id"]) if len(source.get("runs") or []) > 1 else []:
        if run_id == run.eval_run_id:
            continue
        other = await readable(client, run_id)
        ended = {one.trial_id: one for one in await trials_of(client, run_id) if over(other, one)}
        if by(other) != by(run) or taken & {one.task for one in ended.values()}:
            return [(run, trials)]
        found.append((other, ended))
        taken |= {one.task for one in ended.values()}
    return sorted(found, key=lambda one: one[0].eval_run_id)


async def add_column(context: Context, client: Client, root: Path, task: str, run: models.EvalRun, scratch: Path) -> tuple[str, str, int] | None:
    """The answers and scores of a run beside what the table expects. None when the questions are not the table's."""
    saved = task_views(versions(root), task)
    source = next((one for one in saved if one["id"] == (workflow(root, task, saved) or {}).get("source")), saved[0])
    trials = {one.trial_id: one for one in await trials_of(client, run.eval_run_id) if over(run, one)}
    if not trials:
        return None
    parts = await _with_splits(client, source, run, trials)
    rows, given, cells = {}, [], []
    for part, ended in parts:
        reader = Reader(client, [part], Seen(scratch))
        rows |= {case: (row, reader) for case, row in (await reader.rows(sorted({one.task for one in ended.values()}))).items()}
    trials, cases = {key: one for _part, ended in parts for key, one in ended.items()}, sorted(rows)
    for case in cases:
        one, reader = rows[case]
        trial = trials.get(one["runs"][0]["trial_id"])
        files, _more = await reader.files(one["runs"][0], case) if trial else ([], 0)
        shown = cell(trial, files, one["runs"][0])
        if shown.get("reply", "").strip() or shown.get("files"):
            given.append({"case": case, "reply": shown.get("reply", "")})
        criteria = [_("Must not be so: {item}").format(item=item["text"]) if item["negated"] else item["text"] for item in one["criteria"] or []]
        cells.append({"case": case, "after": shown, **({"criteria": criteria} if criteria else {})})
    if not given:
        return None
    made = {"prompt": _("Default components"), "model": _("None"), **make(run, sent(root, run.harness))}
    # A reply is said with its files, which are put in below.
    try:
        page, total, beside = answered(root, task, saved, {"run": {"id": ":".join(part.eval_run_id for part, _ended in parts), **made}, "answers": [{**one, "reply": one["reply"] or BLANK} for one in given]})
    except CliError:
        return None
    save(root, page, task=task)
    link_task(root, page, task, source["title"])
    view = identity(page)
    attach_files(root, view, {"rows": derive(root, view, cells), "runs": beside["runs"]}, scratch)
    newest(root, task, task_views(versions(root), task), view)
    return page, view, total


def _named(root: Path, task: str) -> dict[str, Any]:
    """What is worked on further is the benchmark's own table, also where only a look at its runs is shown."""
    of = looks_at(root, task)
    return {"task_id": of, "kept": False} if of else {"task_id": task}


def _shown(context: Context, root: Path, task: str, ids: list[str], added: tuple[str, str, int], place: dict[str, str]) -> Result:
    page, view, total = added
    result = Result(data={"rows": total, "local": True, **_named(root, task), "view_id": view, "eval_run_ids": ids, "files": count(root, view, total), **({} if looks_at(root, task) else {**to_check(root, view), **settle(root, view)})}, brief=str(total))
    told: dict[str, Any] = {}
    if place and bring_together(root, task, place, told=told) is False:
        result.data.update(workspace_reached=False, **told)
    side_panel.hand_over(context, result, page, place=place)
    return result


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
            seen = Seen(Path(scratch))
            if task is None:
                runs = await asyncio.gather(*(readable(client, one) for one in ids))
                known = await _table_of(root, runs[0], place) if len({run.benchmark for run in runs}) == 1 else None
                seen.of = known or ""
                if known and title is None and not labels and all(run.settled and run.type_ == "agent" for run in runs):
                    added = [await add_column(context, client, root, known, run, seen.into) for run in runs]
                    if added[-1] and all(added):
                        return _shown(context, root, known, ids, added[-1], place)
            done = await fill(client, root, ids, seen, task, title, labels, context.out.progress, place=place, judged=not seen.of)
    view = done.view
    counted = count(root, view, done.rows)
    result = Result(data={"rows": done.rows, "local": True, **_named(root, done.task), "view_id": view, "eval_run_ids": ids, "files": counted,
                          **({"more_files": done.left_out} if done.left_out else {}), **({"to_read": done.unread} if done.unread else {}), **({} if looks_at(root, done.task) else {**to_check(root, view), **settle(root, view)}),
                          **({} if done.tasks_read else {"tasks_read": False}), **({} if done.ended else {"running": True})}, brief=str(done.rows))
    told: dict[str, Any] = {}
    if place and await asyncio.to_thread(bring_together, root, done.task, place, told=told) is False:
        result.data.update(workspace_reached=False, **told)
    side_panel.hand_over(context, result, done.page, place=place)
    return result

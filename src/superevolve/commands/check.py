"""se benchmark check (static | sandbox | agent), se benchmark init and se benchmark preview."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import tempfile
from contextlib import AbstractContextManager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from superevolve_sdk import ApiConnectionError, ApiError, Client, models

from .. import text
from ..comparison import directory as comparisons
from ..comparison_draft import keep, name_of
from ..context import Context, chunks, pack
from ..draft import not_kept, read_draft
from ..errors import FAILED, invalid_input, unanswered, usage, while_waiting
from ..i18n import _, ngettext, spoken, task_locale
from ..output import Result, Table, plain_table
from ..side_panel import open_draft
from ..static_check import BenchmarkStaticReport, check_benchmark_static
from ..templates import ENVIRONMENT_FILE, descriptions, task_files
from .benchmark_policy import DATASET_NAME, ensure_publishable, language_flag
from .delegate import delivery
from .runs import watch

REQUIRED = ("task.toml", "instruction.md", "tests/test.sh")
# SuperEval's form of a prepared environment's ref (environment/se-environment.json).
ENVIRONMENT_REF = re.compile(r"[a-z][a-z0-9-]*@v[1-9][0-9]*")


def verdicts() -> dict[str, str]:
    """The service judges each task (GET /v1/checks/{check_id}); these say its verdicts in words."""
    return {
        "passed": _("passed"),
        "no_solution": _("passed (no solution/solve.sh, so only NOP was checked)"),
        "nop_scored": _("doing nothing scores, so the tests are too loose"),
        "nop_unstable": _("NOP results drifted across repeated runs"),
        "oracle_too_low": _("the reference solution must score above {min}"),
        "oracle_unstable": _("Oracle results drifted across repeated runs (> 0.05)"),
        "tests_visible_in_agent_container": _("/tests is visible inside the agent container (isolation leak)"),
        "error": _("the run failed"),
        "not_run": _("not run (the check ended before this task; this says nothing about the task)"),
    }


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    check = subcommands.add_parser(
        "check",
        parents=[common],
        help=_("check task quality in three layers: static (local), sandbox (2x nop/oracle + isolation), or agent (strong/weak rollout + review)"),
        description=_(
            "Run three-layer benchmark quality checks:\n"
            "  se benchmark check static <dir>   Local offline lint (<2s, zero cost)\n"
            "  se benchmark check sandbox <dir>  Static + cloud 2x NOP/Oracle stability & /tests isolation probe\n"
            "  se benchmark check agent <dir>    Static + cloud strong/weak rollout + independent quality & anti-hack audit\n"
            "Passing a directory directly (`se benchmark check <dir>`) defaults to `sandbox` (static + sandbox)."
        ),
    )
    stages = check.add_subparsers(dest="check_stage", metavar=_("<stage>"), required=True)

    static = stages.add_parser(
        "static",
        parents=[common],
        help=_("run fast local static checks (Harbor format, reward_type, resources, timeouts, permissions, DinD, anti-leakage)"),
    )
    static.add_argument("directory", help=_("a task directory (with task.toml), or a benchmark directory with one subdirectory per task"))
    static.add_argument("--require-solution", action="store_true", help=_("treat missing solution/solve.sh as an error instead of a warning"))
    static.set_defaults(handler=static_check_command)

    sandbox = stages.add_parser(
        "sandbox",
        parents=[common],
        help=_("run local static check, then cloud sandbox check (2x NOP + 2x Oracle stability & /tests invisibility probe)"),
    )
    sandbox.add_argument("directory", nargs="?", help=_("a task directory (with task.toml), or a benchmark directory with one subdirectory per task (omit when polling --check-id)"))
    sandbox.add_argument("--check-id", help=_("poll or resume an existing cloud sandbox check by id"))
    sandbox.add_argument("--request-id", help=_("the request id of this check; after a dropped connection, running the same command again reuses it"))
    sandbox.add_argument("--no-wait", action="store_true", help=_("return check_id immediately after submission without waiting"))
    sandbox.set_defaults(handler=check_command)

    agent = stages.add_parser(
        "agent",
        parents=[common],
        help=_("run local static check, then cloud strong/weak rollout and independent BenchGuard quality & anti-hack audit"),
    )
    agent.add_argument("directory", nargs="?", help=_("a task or benchmark directory (omit when polling an existing --check-id)"))
    agent.add_argument("--check-id", help=_("poll or resume an existing cloud agent check by id"))
    agent.add_argument("--no-wait", action="store_true", help=_("return check_id immediately after submission without waiting"))
    agent.add_argument("--target-driver", help=_("optional target agent driver (paired with --target-model)"))
    agent.add_argument("--target-model", help=_("optional target agent model"))
    agent.add_argument("--target-agent", help=_("optional workspace agent NAME or NAME@vN"))
    agent.add_argument("--max-target-score", type=float, help=_("maximum mean score for continuous rewards (0–1); default 0.9"))
    agent.add_argument("--request-id", help=_("idempotency key for submitting this agent check"))
    agent.set_defaults(handler=agent_check_command)

    init = subcommands.add_parser("init", parents=[common], help=_("write an example task that runs on the default runtime and passes se benchmark check as it is"), description=_(
        "Writes a task that sums the numbers in an input file and has a model judge its one-sentence explanation. It needs no image of its own: "
        "its input files are put in /app on the default runtime. With --environment, the task names a prepared environment instead "
        "(se environments lists the ones this workspace can use)."))
    init.add_argument("directory")
    language_flag(init)
    init.add_argument("--environment", metavar="REF", type=environment_ref, help=_(
        "a prepared environment, such as python-312@v1, written to environment/se-environment.json; se environments lists them"))
    init.set_defaults(handler=init_command)

    preview = subcommands.add_parser("preview", parents=[common], help=_("open a benchmark being written on this computer as a table, to rate its expected answers"), description=_(
        "Saves the questions and expected answers in the directory as the table of a task, and runs nothing. The answers are rated there, or with se table review; "
        "se table criteria then writes the criteria, and se benchmark push NAME makes a benchmark of what was confirmed. Run it again after changing the files: ratings stay with the answers they were given to."))
    preview.add_argument("--name", help=_("the name of the task: its table, its benchmark and its runs all go by it; defaults to the directory's name"))
    preview.add_argument("directory", help=_("a task directory (with task.toml), or a benchmark directory with one subdirectory per task"))
    preview.set_defaults(handler=preview_command)


def environment_ref(value: str) -> str:
    """A prepared environment's ref as SuperEval reads it: <name>@v<version>."""
    if not ENVIRONMENT_REF.fullmatch(value):
        raise argparse.ArgumentTypeError(_("{value} is not an environment ref: write it as <name>@v<version>, as se environments lists them").format(value=value))
    return value


def inspect(directory: Path) -> tuple[list[Path], list[dict[str, str]]]:
    """The task directories (the directory itself when it holds task.toml, else its subdirectories)
    and what each lacks."""
    if (directory / "task.toml").is_file():
        tasks = [directory]
    else:
        tasks = sorted(path for path in directory.iterdir() if path.is_dir() and not path.name.startswith("."))
    problems = [{"task": task.name, "missing": name} for task in tasks for name in REQUIRED if not (task / name).is_file()]
    return tasks, problems


def package_tasks(directory: Path, task_ids: list[str]) -> tuple[Path, list[Path]]:
    """The tar.gz of these tasks of a dataset directory, with its splits.json (the runtime they run
    on), and what to remove after."""
    staging = Path(tempfile.mkdtemp(prefix="se-check-"))
    try:
        for task_id in task_ids:
            shutil.copytree(directory / task_id, staging / task_id, symlinks=True)
        if (directory / "splits.json").is_file():
            shutil.copy2(directory / "splits.json", staging / "splits.json")
        package = pack(staging)
    except BaseException:
        shutil.rmtree(staging)
        raise
    return package, [staging, package.parent]


def _package(directory: Path, single: bool) -> tuple[Path, list[Path]]:
    """The tar.gz of the tasks (one task goes in under its own name) and what to remove after."""
    if not single:
        package = pack(directory)
        return package, [package.parent]
    staging = Path(tempfile.mkdtemp(prefix="se-check-"))
    try:
        shutil.copytree(directory, staging / directory.name, symlinks=True)
        package = pack(staging)
    except BaseException:
        shutil.rmtree(staging)
        raise
    return package, [staging, package.parent]


def _render_static(report: BenchmarkStaticReport) -> Result:
    rows = []
    for item in report.tasks:
        status = _("passed") if item.passed else _("failed")
        rows.append([
            item.task_id,
            item.reward_type or "—",
            str(len(item.errors)),
            str(len(item.warnings)),
            status,
        ])
    notes: list[str] = []
    for err in report.benchmark_errors:
        notes.append(f"[ERROR] [benchmark] {err}")
    for warn in report.benchmark_warnings:
        notes.append(f"[WARN]  [benchmark] {warn}")
    for item in report.tasks:
        for err in item.errors:
            notes.append(f"[ERROR] {item.task_id}: {err}")
        for warn in item.warnings:
            notes.append(f"[WARN]  {item.task_id}: {warn}")
    if report.passed:
        notes.append(_("Static check passed."))
    else:
        notes.append(_("Static check failed; fix the errors above before running sandbox or agent checks."))
    tbl = Table(
        headers=[_("Task"), _("Reward Type"), _("Errors"), _("Warnings"), _("Status")],
        rows=rows,
        right=frozenset({2, 3}),
        notes=notes,
    )
    return Result(
        data=report.to_dict(),
        table=tbl,
        brief="true" if report.passed else "false",
        exit_code=0 if report.passed else FAILED,
    )


def _static(directory: Path, *, require_solution: bool) -> BenchmarkStaticReport:
    """The rules every engine shares, and what the table of a run needs besides: the files of an answer kept."""
    report = check_benchmark_static(directory, require_solution=require_solution)
    for one in report.tasks:
        place = directory / one.task_id if (directory / one.task_id / "task.toml").is_file() else directory
        if lost := not_kept(place):
            one.warnings.append("task.toml: what is written to " + ", ".join(lost) + " is not kept after a run, so the table cannot show it: list it before the first table as "
                                'artifacts = [{ source = "/app/NAME", destination = "NAME" }]')
    return report


async def static_check_command(context: Context, args: argparse.Namespace) -> Result:
    directory = context.path(args.directory)
    ensure_publishable(directory)
    if not directory.is_dir():
        raise invalid_input(_("{path} is not a directory").format(path=args.directory))
    report = _static(directory, require_solution=bool(args.require_solution))
    if not report.tasks and report.benchmark_errors:
        raise invalid_input(_("{path} holds no tasks: it has no task.toml and no subdirectories").format(path=args.directory))
    return _render_static(report)


def watching_check(check_id: str, nop_run: str, oracle_run: str | None, then: str | None) -> AbstractContextManager[None]:
    """Around waiting for a check's runs and reading its verdicts: giving up says the runs go on and
    how to wait for each, and what to do after (`then`, else read the scores)."""
    runs = [run_id for run_id in (nop_run, oracle_run) if run_id is not None]
    resume = [f"se eval status {run_id} --watch" for run_id in runs]
    after = then or _("To wait again: {commands}; once they end, se eval trials <run id> shows each task's score").format(commands=_("; ").join(resume))
    hint = _("the runs {runs} of check {check} go on in the cloud; this computer stopped waiting before they ended. {then}").format(
        runs=_(", ").join(runs), check=check_id, then=after)
    return while_waiting(hint, check_id=check_id, nop_run=nop_run, oracle_run=oracle_run, resume=resume)


def table(check: models.Check) -> Table:
    known = verdicts()
    rows = []
    for task in check.tasks:
        # A verdict added later is shown as the service names it.
        words = known.get(task.verdict, task.verdict).format(min=f"{check.oracle_min_score:g}") if task.verdict is not None else _("not judged yet")
        conclusion = _("{verdict}: {error}").format(verdict=words, error=task.error) if task.error is not None else words
        rows.append([task.task_id, text.score(task.nop), text.score(task.oracle), conclusion])
    return Table(headers=[_("Task"), _("NOP (should be 0)"), _("Oracle (> 0)"), _("Verdict")], rows=rows, right=frozenset({1, 2}))


@dataclass(frozen=True)
class Checked:
    """A check that ran to the end: its runs and each task as the service judged it."""

    nop: models.EvalRun
    oracle: models.EvalRun | None
    check: models.Check

    @property
    def failing(self) -> list[models.CheckedTask]:
        return [task for task in self.check.tasks if not task.passed]

    def failing_in(self, task_ids: set[str]) -> list[models.CheckedTask]:
        return [task for task in self.failing if task.task_id in task_ids]

    def table(self) -> Table:
        """Each task's verdict; a run that ended with an error is noted under the rows."""
        notes = [_("Run {run} {state}: {error} ({code})").format(run=run.eval_run_id, state=text.state(run.state), error=run.error, code=run.error_code)
                 for run in (self.nop, self.oracle) if run is not None and isinstance(run.error, str)]
        return replace(table(self.check), notes=notes)

    def lines(self) -> list[str]:
        return plain_table(self.table())

    def to_dict(self) -> dict[str, object]:
        tasks = [
            {
                "task": task.task_id,
                "nop": task.nop,
                "oracle": task.oracle,
                "verdict": task.verdict,
                "error": task.error,
                "passed": task.passed,
                **{k: v for k, v in task.additional_properties.items() if k in ("nop_scores", "oracle_scores", "nop_delta", "oracle_delta", "tests_hidden")},
            }
            for task in self.check.tasks
        ]
        return {"stage": "sandbox", "passed": not self.failing, "check_id": self.check.check_id, "tasks": tasks, "nop_run": self.nop.eval_run_id,
                "oracle_run": self.oracle.eval_run_id if self.oracle is not None else None,
                "without_solution": [task.task_id for task in self.check.tasks if not task.solution]}


def advice(failing: list[models.CheckedTask]) -> list[str]:
    """What to do about the tasks that did not pass: fix those the check failed, check again those it did not run."""
    broken = sum(task.verdict != "not_run" for task in failing)
    lines = [ngettext("{count} task did not pass. For one that hit an error, se eval trials <run id> shows the error type.",
                      "{count} tasks did not pass. For one that hit an error, se eval trials <run id> shows the error type.", broken).format(count=broken)] if broken else []
    if broken < len(failing):
        lines.append(ngettext("{count} task was not run: see why the check's runs above ended, deal with it, and check again.",
                              "{count} tasks were not run: see why the check's runs above ended, deal with it, and check again.",
                              len(failing) - broken).format(count=len(failing) - broken))
    return lines


async def await_check(context: Context, client: Client, check_id: str, nop_run: str, oracle_run: str | None, then: str | None) -> Checked:
    """Waits for a check's nop and oracle runs, then reads the service's verdict on each task."""
    with watching_check(check_id, nop_run, oracle_run, then):
        context.out.progress(_("NOP run {run}").format(run=nop_run))
        nop = await watch(context, client, nop_run)
        oracle = None
        if oracle_run is not None:
            context.out.progress(_("ORACLE run {run}").format(run=oracle_run))
            oracle = await watch(context, client, oracle_run)
        check = await client.get("/v1/checks/{check_id}", path={"check_id": check_id}, model=models.Check)
    return Checked(nop, oracle, check)


async def run_check(
    context: Context,
    client: Client,
    package: Path,
    count: int,
    then: str | None,
    request_id: str | None = None,
    *,
    wait: bool = True,
) -> Checked | models.CheckStarted:
    """Uploads the tasks and (when wait=True) waits for the service's verdict on each."""
    context.out.progress(ngettext("Uploading {count} task ({size}) to run sandbox checks in the cloud...",
                                  "Uploading {count} tasks ({size}) to run sandbox checks in the cloud...", count)
                         .format(count=count, size=text.size(package.stat().st_size)))
    with package.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    with delivery(context, "eval", ["check", digest], request_id, flag="--request-id") as key:
        try:
            started = await client.post("/v1/checks", content=chunks(package), content_type="application/gzip",
                                        headers={"content-length": str(package.stat().st_size)}, idempotency_key=key,
                                        model=models.CheckStarted)
        except (ApiConnectionError, ApiError) as error:
            raise unanswered(error, _("no receipt came back for the check; running the same command again reuses this request"), idempotency_key=key) from error
        if not wait:
            return started
        oracle = started.oracle.eval_run_id if isinstance(started.oracle, models.EvalRun) else None
        return await await_check(context, client, started.check_id, started.nop.eval_run_id, oracle, then)


async def check_command(context: Context, args: argparse.Namespace) -> Result:
    check_id = getattr(args, "check_id", None)
    if check_id and args.directory:
        raise usage(_("give either a directory or --check-id, not both"))
    if not check_id and not args.directory:
        raise usage(_("give a task/benchmark directory or --check-id <id>"))

    no_wait = bool(getattr(args, "no_wait", False))
    if check_id:
        async with context.client() as client:
            check = await client.get("/v1/checks/{check_id}", path={"check_id": check_id}, model=models.Check)
            if not no_wait and check.state not in ("ended", "finished", "failed", "cancelled"):
                outcome = await await_check(context, client, check.check_id, check.nop_run_id, check.oracle_run_id, None)
            else:
                nop_run = await client.get("/v1/eval-runs/{run_id}", path={"run_id": check.nop_run_id}, model=models.EvalRun)
                oracle_run = (
                    await client.get("/v1/eval-runs/{run_id}", path={"run_id": check.oracle_run_id}, model=models.EvalRun)
                    if check.oracle_run_id is not None
                    else None
                )
                outcome = Checked(nop_run, oracle_run, check)
        failing = outcome.failing
        verdict = outcome.table()
        after = advice(failing) if failing else [_("All tasks passed: they are ready for evaluation runs in the cloud.")]
        return Result(
            data=outcome.to_dict(),
            table=replace(verdict, notes=[*verdict.notes, *after]),
            brief="true" if not failing else "false",
            exit_code=FAILED if failing else 0,
        )

    directory = context.path(args.directory)
    ensure_publishable(directory)
    if not directory.is_dir():
        raise invalid_input(_("{path} is not a directory").format(path=args.directory))
    tasks, problems = inspect(directory)
    if not tasks:
        raise invalid_input(_("{path} holds no tasks: it has no task.toml and no subdirectories").format(path=args.directory))
    if problems:
        incomplete = len({item["task"] for item in problems})
        lines = [_("{task}: missing {name}").format(task=item["task"], name=item["missing"]) for item in problems] + [
            ngettext("{count} task is missing files; nothing was uploaded.", "{count} tasks are missing files; nothing was uploaded.", incomplete).format(count=incomplete)]
        return Result(data={"passed": False, "local_problems": problems, "tasks": []}, lines=lines, brief="false", exit_code=FAILED)

    static_report = _static(directory, require_solution=False)
    if not static_report.passed:
        res = _render_static(static_report)
        return Result(
            data={**static_report.to_dict(), "static": static_report.to_dict(), "tasks": []},
            table=res.table,
            brief="false",
            exit_code=FAILED,
        )

    no_wait = bool(getattr(args, "no_wait", False))
    package, temporary = _package(directory, single=tasks == [directory])
    try:
        async with context.client() as client:
            outcome = await run_check(context, client, package, len(tasks), None, args.request_id, wait=not no_wait)
    finally:
        for path in temporary:
            shutil.rmtree(path)

    if isinstance(outcome, models.CheckStarted):
        oracle_id = outcome.oracle.eval_run_id if isinstance(outcome.oracle, models.EvalRun) else None
        data = {
            "stage": "sandbox",
            "state": "running",
            "check_id": outcome.check_id,
            "nop_run": outcome.nop.eval_run_id,
            "oracle_run": oracle_id,
            "tasks": list(outcome.tasks),
            "static": static_report.to_dict(),
        }
        lines = [
            _("Submitted sandbox check {check_id} (NOP run {nop}{ora}).").format(
                check_id=outcome.check_id,
                nop=outcome.nop.eval_run_id,
                ora=f", Oracle run {oracle_id}" if oracle_id else "",
            ),
            _("Poll with: se eval status {nop} --watch").format(nop=outcome.nop.eval_run_id),
        ]
        return Result(data=data, lines=lines, brief=outcome.check_id, exit_code=0)

    failing = outcome.failing
    verdict = outcome.table()
    static_warn_notes = [
        f"[WARN] {item.task_id}: {w}" for item in static_report.tasks for w in item.warnings
    ]
    after = advice(failing) if failing else [_("All tasks passed: they are ready for evaluation runs in the cloud.")]
    return Result(
        data={**outcome.to_dict(), "static": static_report.to_dict()},
        table=replace(verdict, notes=[*verdict.notes, *static_warn_notes, *after]),
        brief="true" if not failing else "false",
        exit_code=FAILED if failing else 0,
    )


def _render_agent_check(payload: dict[str, Any]) -> Result:
    state = str(payload.get("state") or "running")
    passed = payload.get("passed")
    check_id = str(payload.get("check_id") or "")
    tasks = payload.get("tasks") or []
    rows = []
    notes: list[str] = []
    for t in tasks:
        flags = ", ".join(t.get("flags") or []) or "—"
        rows.append([
            str(t.get("task_id") or ""),
            str(t.get("reward_type") or "—"),
            text.score(t.get("strong_score")),
            text.score(t.get("weak_score")),
            flags,
            str(t.get("state") or ""),
        ])
        if t.get("reason"):
            notes.append(f"[{t.get('task_id')}] {t.get('reason')}")
    summary_parts = [f"check_id={check_id}", f"state={state}"]
    if payload.get("strong_mean") is not None and payload.get("weak_mean") is not None:
        summary_parts.append(f"strong={payload['strong_mean']:.2f} vs weak={payload['weak_mean']:.2f}")
    if payload.get("benchmark_coverage_score") is not None:
        summary_parts.append(f"coverage={payload['benchmark_coverage_score']:.2f}")
    if payload.get("error"):
        notes.append(f"Error: {payload['error']}")
    for issue in payload.get("issues") or []:
        notes.append(f"- {issue}")
    notes.insert(0, " | ".join(summary_parts))
    tbl = Table(
        headers=[_("Task"), _("Reward Type"), _("Strong"), _("Weak"), _("Flags"), _("Status")],
        rows=rows,
        right=frozenset({2, 3}),
        notes=notes,
    )
    if state in ("queued", "running"):
        return Result(data={"stage": "agent", **payload}, table=tbl if rows else None, lines=None if rows else notes, brief=check_id, exit_code=0)
    ok = bool(passed)
    return Result(data={"stage": "agent", **payload}, table=tbl, brief="true" if ok else "false", exit_code=0 if ok else FAILED)


async def agent_check_command(context: Context, args: argparse.Namespace) -> Result:
    if bool(args.target_driver) != bool(args.target_model):
        raise usage(_("--target-driver and --target-model must be given together"))
    if args.check_id and args.directory:
        raise usage(_("give either a directory or --check-id, not both"))
    if not args.check_id and not args.directory:
        raise usage(_("give a task/benchmark directory or --check-id <id>"))

    no_wait = bool(args.no_wait)
    if args.check_id:
        async with context.client() as client:
            payload = await client.get("/v1/checks/agent/{check_id}", engine="autobench", path={"check_id": args.check_id})
            if not no_wait:
                while isinstance(payload, dict) and payload.get("state") in ("queued", "running"):
                    await context.sleep(context.poll)
                    payload = await client.get("/v1/checks/agent/{check_id}", engine="autobench", path={"check_id": args.check_id})
        return _render_agent_check(payload if isinstance(payload, dict) else {"check_id": args.check_id, "state": "error", "passed": False})

    directory = context.path(args.directory)
    ensure_publishable(directory)
    if not directory.is_dir():
        raise invalid_input(_("{path} is not a directory").format(path=args.directory))
    static_report = _static(directory, require_solution=False)
    if not static_report.tasks and static_report.benchmark_errors:
        raise invalid_input(_("{path} holds no tasks: it has no task.toml and no subdirectories").format(path=args.directory))
    if not static_report.passed:
        res = _render_static(static_report)
        return Result(data={**static_report.to_dict(), "static": static_report.to_dict()}, table=res.table, brief="false", exit_code=FAILED)

    query: dict[str, Any] = {}
    if args.target_driver and args.target_model:
        query["target_driver"] = args.target_driver
        query["target_model"] = args.target_model
    if args.target_agent:
        query["target_agent"] = args.target_agent
    if args.max_target_score is not None:
        query["max_target_score"] = str(args.max_target_score)

    single = (directory / "task.toml").is_file()
    package, temporary = _package(directory, single=single)
    try:
        with package.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        async with context.client() as client:
            with delivery(context, "autobench", ["agent_check", digest], args.request_id, flag="--request-id") as key:
                try:
                    payload = await client.post(
                        "/v1/checks/agent",
                        engine="autobench",
                        query=query or None,
                        content=chunks(package),
                        content_type="application/gzip",
                        headers={"content-length": str(package.stat().st_size)},
                        idempotency_key=key,
                    )
                except (ApiConnectionError, ApiError) as error:
                    raise unanswered(
                        error,
                        _("no receipt came back for the agent check; run again with --request-id {key}").format(key=key),
                        idempotency_key=key,
                    ) from error
            if not isinstance(payload, dict) or not payload.get("check_id"):
                raise invalid_input(_("agent check service returned an unexpected response"))
            check_id = str(payload["check_id"])
            if not no_wait:
                context.out.progress(_("Agent check {check_id} running (rollouts + independent audit)...").format(check_id=check_id))
                while payload.get("state") in ("queued", "running"):
                    await context.sleep(context.poll)
                    payload = await client.get("/v1/checks/agent/{check_id}", engine="autobench", path={"check_id": check_id})
    finally:
        for path in temporary:
            shutil.rmtree(path)

    return _render_agent_check(payload)


async def init_command(context: Context, args: argparse.Namespace) -> Result:
    directory = context.path(args.directory)
    result = init_task(directory, args.directory, args.language, args.environment)
    open_draft(context, result, directory.parent)
    return result


async def preview_command(context: Context, args: argparse.Namespace) -> Result:
    directory = context.path(args.directory).resolve()
    if (directory / "task.toml").is_file():
        directory = directory.parent
    if not directory.is_dir():
        raise invalid_input(_("{path} is not a directory").format(path=args.directory))
    draft = read_draft(directory)
    if not draft["tasks"]:
        raise invalid_input(_("{path} has no task: a task is a subdirectory with task.toml").format(path=args.directory))
    lacking = {"prompt": _("question"), "answer": _("reference answer"), "criteria": _("grading")}
    unclear = _("which file is handed in: {files}")
    tasks = [{"id": task["id"], "title": task["title"], "missing": [name for name in lacking if not task[name]]} for task in draft["tasks"]]
    for info, task in zip(tasks, draft["tasks"], strict=True):
        info["hands_in"] = task["hands_in"]
        if task["unclear"]:
            info["unclear"] = task["unclear"]
        if "delivery" in task:
            info["delivery"] = task["delivery"]
    result = Result(data={"directory": str(directory), "title": draft["title"], "tasks": tasks}, brief=str(len(tasks)), lines=[draft["title"], *([_("Name the file to hand in the same way in the question and in the expected answer, or list it in task.toml as [metadata] deliverables: the table shows that file and nothing else")] if any("unclear" in task for task in tasks) else [])], table=Table(
        headers=[_("Task"), _("Title"), _("Not written yet")], rows=[[task["id"], task["title"], _(", ").join([*(lacking[name] for name in task["missing"]), *([unclear.format(files=_(", ").join(task["unclear"]))] if "unclear" in task else [])]) or "—"] for task in tasks]))
    if any("prompt" in task["missing"] for task in tasks):  # Still being written: shown as it is, and saved once every task asks something.
        open_draft(context, result, directory)
        return result
    root = comparisons(context.home)
    name = args.name or name_of(root, directory)
    if not DATASET_NAME.match(name):
        raise invalid_input(_("{name} cannot be a benchmark name: use 2 to 63 lowercase letters, digits and hyphens, and choose another with --name").format(name=name))
    from .table import have
    from .table import table as open_table
    await have(context, root, name)
    keep(root, directory, name)
    saved = await open_table(context, argparse.Namespace(source=[], task=name, title=None, labels=None, skill=None, change=None, scope=None, questions=False, redraft=False, row=None))
    result.data.update({key: value for key, value in saved.data.items() if key not in result.data})
    result.lines += saved.lines
    return result


def init_task(directory: Path, label: str, language: str | None, environment: str | None = None) -> Result:
    if directory.exists() and (not directory.is_dir() or any(directory.iterdir())):
        raise invalid_input(_("{path} already exists and is not an empty directory").format(path=label))
    with task_locale(language or spoken()):
        files = task_files()
    if environment is not None:
        files = {**files, ENVIRONMENT_FILE: json.dumps({"ref": environment}) + "\n"}
    for name, content in files.items():
        target = directory / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        if name.endswith(".sh"):
            target.chmod(0o755)
    lines = [_("Wrote the task {path}:").format(path=label), *[f"  {name:<20} {description}" for name, description in descriptions().items()],
             _("This example task passes the check as it is. Make it your own task, then run: se benchmark check {path}").format(path=label)]
    return Result(data={"directory": str(directory), "files": sorted(files)}, lines=lines, brief=str(directory))

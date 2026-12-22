"""se benchmark check: a nop run and an oracle run over tasks in the cloud (/v1/checks); se benchmark init: a task to start from."""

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

from superevolve_sdk import ApiConnectionError, ApiError, Client, models

from .. import text
from ..context import Context, chunks, pack
from ..errors import FAILED, invalid_input, unanswered, while_waiting
from ..i18n import _, ngettext, spoken, task_locale
from ..output import Result, Table, plain_table
from ..templates import ENVIRONMENT_FILE, descriptions, task_files
from .benchmark_policy import language_flag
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
        "oracle_too_low": _("the reference solution scores under {min}"),
        "error": _("the run failed"),
        "not_run": _("not run (the check ended before this task; this says nothing about the task)"),
    }


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    check = subcommands.add_parser("check", parents=[common], help=_(
        "check tasks in the cloud: NOP must score 0, and Oracle (the reference solution) must reach the passing score"), description=_(
        "First checks on this computer that task.toml, instruction.md and tests/test.sh are all there, then uploads the tasks and runs "
        "NOP and Oracle once each in the cloud; the service judges them against the passing score. Exits 1 when a task does not pass. "
        "When you push back a benchmark you pulled, every task you changed needs a passing check."))
    check.add_argument("directory", help=_("a task's directory (with task.toml), or a benchmark directory with one subdirectory per task"))
    check.add_argument("--request-id", help=_("the request id of this check; after a dropped connection, running the same command again reuses it"))
    check.set_defaults(handler=check_command)
    init = subcommands.add_parser("init", parents=[common], help=_("write an example task that runs on the default runtime and passes se benchmark check as it is"), description=_(
        "Writes a task that sums the numbers in an input file and has a model judge its one-sentence explanation. It needs no image of its own: "
        "its input files are put in /app on the default runtime. With --environment, the task names a prepared environment instead "
        "(se environments lists the ones this workspace can use)."))
    init.add_argument("directory")
    language_flag(init)
    init.add_argument("--environment", metavar="REF", type=environment_ref, help=_(
        "a prepared environment, such as python-312@v1, written to environment/se-environment.json; se environments lists them"))
    init.set_defaults(handler=init_command)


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
    return Table(headers=[_("Task"), _("NOP (should be 0)"), _("Oracle (should be 1)"), _("Verdict")], rows=rows, right=frozenset({1, 2}))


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
        tasks = [{"task": task.task_id, "nop": task.nop, "oracle": task.oracle, "verdict": task.verdict, "error": task.error, "passed": task.passed} for task in self.check.tasks]
        return {"passed": not self.failing, "check_id": self.check.check_id, "tasks": tasks, "nop_run": self.nop.eval_run_id,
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


async def run_check(context: Context, client: Client, package: Path, count: int, then: str | None, request_id: str | None = None) -> Checked:
    """Uploads the tasks and waits for the service's verdict on each (await_check)."""
    context.out.progress(ngettext("Uploading {count} task ({size}) to run NOP and Oracle once each in the cloud...",
                                  "Uploading {count} tasks ({size}) to run NOP and Oracle once each in the cloud...", count)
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
        oracle = started.oracle.eval_run_id if isinstance(started.oracle, models.EvalRun) else None
        return await await_check(context, client, started.check_id, started.nop.eval_run_id, oracle, then)


async def check_command(context: Context, args: argparse.Namespace) -> Result:
    directory = context.path(args.directory)
    if any((parent / ".se-acceptance").is_file() for parent in (directory, *directory.parents)):
        raise invalid_input(_("Internal acceptance data cannot be registered as a benchmark. Run the acceptance checks locally."))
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
    package, temporary = _package(directory, single=tasks == [directory])
    try:
        async with context.client() as client:
            checked = await run_check(context, client, package, len(tasks), None, args.request_id)
    finally:
        for path in temporary:
            shutil.rmtree(path)
    failing = checked.failing
    verdict = checked.table()
    after = advice(failing) if failing else [_("All tasks passed: they are ready for evaluation runs in the cloud.")]
    return Result(data=checked.to_dict(), table=replace(verdict, notes=[*verdict.notes, *after]), brief="true" if not failing else "false",
                  exit_code=FAILED if failing else 0)


async def init_command(context: Context, args: argparse.Namespace) -> Result:
    directory = context.path(args.directory)
    if directory.exists() and (not directory.is_dir() or any(directory.iterdir())):
        raise invalid_input(_("{path} already exists and is not an empty directory").format(path=args.directory))
    with task_locale(args.language or spoken()):
        files = task_files()
    if args.environment is not None:
        files = {**files, ENVIRONMENT_FILE: json.dumps({"ref": args.environment}) + "\n"}
    for name, content in files.items():
        target = directory / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        if name.endswith(".sh"):
            target.chmod(0o755)
    lines = [_("Wrote the task {path}:").format(path=args.directory), *[f"  {name:<20} {description}" for name, description in descriptions().items()],
             _("This example task passes the check as it is. Make it your own task, then run: se benchmark check {path}").format(path=args.directory)]
    return Result(data={"directory": str(directory), "files": sorted(files)}, lines=lines, brief=str(directory))

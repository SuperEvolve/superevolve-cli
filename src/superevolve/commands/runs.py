"""se eval run|status|trials|list|cancel (and artifacts|download, files.py): evaluation runs of a benchmark split; candidate upload for se agent candidate."""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import tempfile
import time
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path
from typing import Any

from superevolve_sdk import (
    ApiError,
    Client,
    models,
    upload_harness_candidate,
    wait_for_eval_run,
)

from .. import text
from ..context import Context, packed
from ..errors import FAILED, REFUSED, CliError, invalid_input, usage, while_waiting
from ..i18n import _, ngettext
from ..make_names import driver_name
from ..output import Result, Table
from ..side_panel import progress_link
from . import files, positive

ENDED_BADLY = ("failed", "cancelled")


DRIVERS = tuple(models.StartEvalRunRequestAgentName)


def driver_help() -> str:
    """Which driver runs where: shared by se eval run --harness and se evolve start --driver."""
    return _(
        "dsh runs on the default runtime. claude, codex and opencode need every task to name a prepared environment that lists them "
        "(environment/se-environment.json; se environments lists them). A task image of your own (a Dockerfile or docker_image in the task) "
        "needs custom task images, which neither hosted site has enabled yet")


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    actions = subcommands.add_parser("eval", parents=[common], help=_("evaluation runs: start one, follow it, read each task's result and the files it left")).add_subparsers(
        dest="action", metavar=_("<action>"), required=True)
    run = actions.add_parser("run", parents=[common], help=_("start an evaluation run; by default, wait until it finishes"), description=_(
        "Runs one split of a benchmark. nop does nothing, oracle runs the reference solution, agent has the chosen driver work the tasks. "
        "--harness, -m, --skill, --agent, --entrypoint or --ak make it an agent run; without any of them, name the type with -t. "
        "A finished run becomes a column of the table of the benchmark."))
    run.add_argument("benchmark", metavar="BENCHMARK[@VERSION]", help=_("the benchmark's name; add @<version> for a version, otherwise its default is used"))
    run.add_argument("-s", "--split", help=_("the split: train, dev, test, ...; required when the benchmark has more than one split"))
    run.add_argument("-t", "--type", choices=("nop", "oracle", "agent"), default=None, help=_(
        "the run type; agent when --harness, -m, --skill, --agent, --entrypoint or --ak is given, required otherwise"))
    run.add_argument("--harness", choices=(*DRIVERS, "workbuddy"), help=_(
        "what the agent runs in. When left out: with --agent, what that agent is for (an uploaded directory is recognized by its files), otherwise dsh. {drivers}").format(drivers=driver_help()))
    run.add_argument("-m", "--model", help=_("the model under test, by its own name; se models lists the platform's"))
    run.add_argument("--model-source", choices=("platform", "own"), default="platform", help=_(
        "whose model it is: platform (the default) is charged to your credits; own is the account the harness is signed in with on this computer, and never falls back to the platform. "
        "workbuddy and dsh take platform only. With own and --agent, the model of a running se bridge answers"))
    run.add_argument("--skill", metavar="SKILL", help=_("the skill under test, by its name on this computer or the directory of its SKILL.md"))
    run.add_argument("--command", dest="starts", metavar="COMMAND", help=_(
        "with --harness custom: what starts your agent. It gets a question on standard input and prints the answer; {model} stands for the model"))
    run.add_argument("--state-dir", action="append", metavar="DIR", help=_("with --command: a directory in your home the agent may write to besides its session's own; repeatable"))
    # How harness_of reads it (local_harness).
    run.add_argument("--agent", metavar="AGENT", help=_(
        "the agent to run: a path (./NAME, ../NAME, ~/NAME, a/b or /abs; a directory is packed) is uploaded as a candidate first; "
        "anything else is an agent in the workspace (NAME or NAME@vN) or a candidate id, which the service resolves. "
        "A bare NAME is never read as a path: write ./NAME for the directory NAME here"))
    run.add_argument("--entrypoint", help=_("for the custom driver: the path of the ACP script inside the package"))
    run.add_argument("-n", "--concurrency", type=positive, help=_("how many tasks run at once; by default as many as suits where it runs"))
    run.add_argument("-k", "--attempts", type=positive, default=1, help=_("how many times each task runs; defaults to 1"))
    run.add_argument("--tasks", nargs="+", metavar="TASK", help=_("run only these tasks; * ? [...] patterns work; all must be in the chosen split"))
    run.add_argument("-l", "--limit", type=positive, help=_("take only the first N tasks of the split, in its fixed order"))
    run.add_argument("--runtime", help=_("the sandbox runtime (see se runtimes)"))
    run.add_argument("--ak", action="append", default=[], metavar="KEY=VALUE", help=_(
        "a driver argument. deadline_sec is the time limit per task, in seconds. tools=true lets the agent find and call "
        "the workspace's tools while it works; each successful call costs its price"))
    run.add_argument("--judge-model", metavar="PROVIDER/MODEL", help=_("platform model for grading, from se models. Omit for the platform default or tasks graded by rules alone"))
    run.add_argument("--verifier-env", help=argparse.SUPPRESS)
    run.add_argument("--wait", action=argparse.BooleanOptionalAction, default=True, help=_("wait until the run ends (the default); --no-wait returns once it is submitted"))
    run.add_argument("--dry-run", action="store_true", help=_("check the benchmark, split and tasks and say how many trials it would make, without submitting"))
    run.set_defaults(handler=run_command)

    status = actions.add_parser("status", parents=[common], help=_("show a run's state, progress and scores"))
    status.add_argument("run_id")
    status.add_argument("--watch", action="store_true", help=_("keep refreshing until it ends; exits 1 when it fails or is cancelled"))
    status.set_defaults(handler=status_command)
    trials = actions.add_parser("trials", parents=[common], help=_("show each task's score and error type (a held-out split gives the total only)"))
    trials.add_argument("run_id")
    trials.set_defaults(handler=trials_command)
    listing = actions.add_parser("list", parents=[common], help=_("list the runs you started, newest first"))
    listing.add_argument("-l", "--limit", type=positive, default=20, help=_("list at most this many; defaults to 20"))
    listing.set_defaults(handler=list_command)
    cancel = actions.add_parser("cancel", parents=[common], help=_("cancel a run; what it already used is still charged"))
    cancel.add_argument("run_id")
    cancel.set_defaults(handler=cancel_command)
    files.register(actions, common)
    from .table import (
        register_table,  # It downloads benchmarks, whose commands read this module.
    )
    register_table(actions, common)


def check_judge(catalog: models.ListModelsResponse200, choice: str) -> None:
    if not any(model.id == choice and model.provider != "bridge" for model in catalog.models):
        raise CliError("model_unavailable", _("--judge-model needs a platform model ID from se models"), REFUSED)


def pairs(values: list[str], flag: str) -> dict[str, Any]:
    """KEY=VALUE pairs; a value that reads as JSON (a number, true) is taken as that."""
    found: dict[str, Any] = {}
    for item in values:
        key, sep, value = item.partition("=")
        if not sep or not key:
            raise usage(_("{flag} {item}: write it as KEY=VALUE").format(flag=flag, item=item))
        try:
            found[key] = json.loads(value)
        except ValueError:
            found[key] = value
    return found


def run_type(args: argparse.Namespace) -> str:
    """The run type: what -t says, else agent when anything only an agent run takes is given.
    Neither is a mistake, not a nop run, which would score 0 as an agent that failed does. Agent options with -t nop or -t oracle are a mistake, never dropped."""
    given = [flag for flag, value in (("--harness", args.harness), ("-m", args.model), ("--skill", args.skill), ("--agent", args.agent), ("--entrypoint", args.entrypoint), ("--ak", args.ak))
             if value]
    if args.type in ("nop", "oracle") and given:
        raise usage(_("{flags} make an agent run, but -t is {type}: leave out -t, or write -t agent").format(flags=_(", ").join(given), type=args.type))
    if args.type is None and not given:
        raise usage(_("nothing says what works the tasks: give --agent, --harness or -m; -t nop does nothing and -t oracle runs the reference solutions"))
    return args.type or "agent"


def request_of(args: argparse.Namespace) -> dict[str, Any]:
    bridged = args.model_source == "own"
    if bridged and (args.harness not in (None, "opencode") or not args.model):
        raise usage(_("with --agent, a model of your own answers through se bridge: name it with -m, and use --harness opencode"))
    if args.skill and (args.agent is not None or args.harness == "custom"):
        raise usage(_("--skill sets the agent up with that skill alone: it does not go with --agent or --harness custom"))
    args.type = run_type(args)
    args.concurrency = args.concurrency or (1 if bridged else 3)
    if bridged:
        args.harness = "opencode"
    name, _sep, version = args.benchmark.rpartition("@") if "@" in args.benchmark else (args.benchmark, "", "")
    if not name:
        raise usage(_("{benchmark}: write it as <benchmark> or <benchmark>@<version>").format(benchmark=args.benchmark))
    benchmark: dict[str, Any] = {"name": name}
    if version:
        benchmark["version"] = int(version) if version.isdigit() else version
    if args.split is not None:
        benchmark["split"] = args.split
    body: dict[str, Any] = {"type": args.type, "benchmark": benchmark, "concurrency": args.concurrency, "attempts": args.attempts}
    if args.tasks:
        body["tasks"] = args.tasks
    if args.limit is not None:
        body["limit"] = args.limit
    if args.runtime is not None:
        body["sandbox"] = {"runtime": args.runtime}
    if args.verifier_env is not None:
        raise usage(_("--verifier-env is unsupported. To select the grading model, use --judge-model PROVIDER/MODEL"))
    if args.judge_model is not None:
        body["judge_model"] = args.judge_model
    if args.type == "agent":
        # With --agent and no --harness, the agent says which: a named version is for one (the
        # service runs it), an uploaded directory's files mark one (run_command).
        agent: dict[str, Any] = {} if args.harness is None and args.agent is not None else {"name": args.harness or "dsh"}
        if args.model is not None:
            agent["model"] = f"bridge/{args.model}" if bridged else args.model
        if args.ak:
            agent["kwargs"] = pairs(args.ak, "--ak")
        if args.entrypoint is not None:
            if args.agent is None or args.harness not in (None, "custom"):
                raise usage(_("--entrypoint is only for the custom driver with --agent"))
            agent["name"] = "custom"
            agent.setdefault("kwargs", {})["adapter_spec"] = {"entrypoint": args.entrypoint}
        elif args.harness == "custom":
            raise usage(_("the custom driver needs --entrypoint"))
        body["agent"] = agent
    return body


async def upload_candidate_path(client: Client, path: Path) -> models.HarnessCandidate:
    if not path.is_dir():
        return await upload_harness_candidate(client, path)
    with packed(path) as package:
        return await upload_harness_candidate(client, package)


def local_harness(value: str) -> bool:
    """A path written as one (`./x`, `../x`, `~/x`, `a/b`, `/abs`) is a local agent. Agent names
    hold no `/` and never start with `.` or `~`, so `support` is always the workspace's, even when
    `se agent pull support` left a `./support` directory beside it (`named_like_directory` says so)."""
    return "/" in value or value.startswith((".", "~"))


def named_like_directory(context: Context, value: str) -> None:
    """--agent NAME with a directory NAME here: NAME still means the workspace's agent, and the
    notice says how to upload the directory instead."""
    if not local_harness(value) and context.path(value).is_dir():
        context.out.notice("agent_name_not_path", _(
            "--agent {name} means the agent {name} in the workspace, not the directory {name} here; to upload the directory, write --agent ./{name}").format(name=value))


async def harness_of(context: Context, client: Client, value: str, *, bridged: bool = False) -> tuple[str, str | None]:
    """--agent: a path is uploaded as a candidate (a directory is packed first), which answers the
    driver its files mark; anything else is a reference (NAME, NAME@vN or a candidate's id) the
    service resolves."""
    named_like_directory(context, value)
    if not local_harness(value):
        return value, None
    path = context.path(value)
    if not path.exists():
        raise usage(_("--agent {value}: no such path").format(value=value))
    if bridged:
        from .bridge import check_archive
        with packed(path) if path.is_dir() else nullcontext(path) as package:
            check_archive(package)
            uploaded = await upload_harness_candidate(client, package)
    else:
        uploaded = await upload_candidate_path(client, path)
    context.out.progress(ngettext("Uploaded candidate {candidate} ({count} file)", "Uploaded candidate {candidate} ({count} files)", uploaded.file_count)
                         .format(candidate=uploaded.candidate_id, count=uploaded.file_count))
    return uploaded.candidate_id, uploaded.detected_agent


async def watch(context: Context, client: Client, run_id: str) -> models.EvalRun:
    """Waits until the run has settled, printing a line whenever its progress changes."""
    started = time.monotonic()
    last: list[str] = []

    def report(run: models.EvalRun) -> None:
        line = text.progress(run, time.monotonic() - started)
        if line.split("] ", 1)[1] not in last:
            context.out.progress(line)
            last[:] = [line.split("] ", 1)[1]]

    return await wait_for_eval_run(client, run_id, interval=context.poll, patience=context.patience, on_reading=report)


def watching(run_id: str) -> AbstractContextManager[None]:
    """Around waiting for one run: giving up says the run goes on and how to wait for it again."""
    resume = f"se eval status {run_id} --watch"
    hint = _("run {run} goes on in the cloud; this computer stopped waiting before it ended. To wait again: {resume}").format(run=run_id, resume=resume)
    return while_waiting(hint, eval_run_id=run_id, resume=[resume])


def summary(run: models.EvalRun) -> list[str]:
    trials = run.trials
    lines = [_("Run {run}  {state}  finished {finished}/{total}  {rewards}").format(
        run=run.eval_run_id, state=text.state(run.state), finished=trials.finished, total=trials.total, rewards=text.rewards(run))]
    lines.extend(text.judge_lines(run.manifest.judge_model_snapshot))
    if run.settled and isinstance(run.usage, models.EvalRunUsage):
        amounts = run.usage.to_dict()
        if "charged_credits" in amounts:
            total = amounts["charged_credits"]["sum"]
            lines.append(_("  charged {amount} for this run (sandboxes and search included)").format(amount=text.credits(total))
                         if total is not None else _("  no charges recorded yet"))
        if "model_credits" in amounts:
            detail = text.model_charge(amounts["model_credits"]["sum"], amounts.get("agent_model_credits", {}).get("sum"),
                                       amounts.get("verifier_model_credits", {}).get("sum"))
            retries = ngettext(", {count} retry included", ", {count} retries included", run.retries).format(count=run.retries) if run.retries else ""
            lines.append(f"  {detail}{retries}")
    if isinstance(run.error, str):
        lines.append("  " + _("{message} ({code})").format(message=run.error, code=run.error_code))
    for task in run.invalid_tasks if isinstance(run.invalid_tasks, list) else []:
        lines.append(f"  {task.task_id}: {task.error}")
    return lines


def ended(run: models.EvalRun, waited: bool) -> Result:
    lines = summary(run)
    lines.append(text.held_out(run) if run.holdout else _("Each task's result: se eval trials {run}").format(run=run.eval_run_id))
    if run.settled and not run.holdout and run.trials.finished:
        lines.append(_("What each task handed in, its scores, criteria and standard answers in one table: se table show {run}").format(run=run.eval_run_id))
    return Result(data={"eval_run": run.to_dict()}, lines=lines, brief=run.eval_run_id, exit_code=FAILED if waited and run.state in ENDED_BADLY else 0)


def select(pool: list[str], names: list[str] | None, limit: int | None, where: str) -> list[str]:
    """The tasks a run would take, as the service picks them: those named (a name with * ? [ ]
    matches within the split), else all, in the split's order; then the first `limit`."""
    chosen = pool
    if names:
        picked: set[str] = set()
        outside = []
        for name in names:
            hits = [task for task in pool if fnmatch.fnmatchcase(task, name)] if re.search(r"[*?\[]", name) else [name] if name in pool else []
            if not hits:
                outside.append(name)
            picked.update(hits)
        if outside:
            message = ngettext("{count} task is not in {where}; the run was not submitted", "{count} tasks are not in {where}; the run was not submitted",
                               len(outside)).format(count=len(outside), where=where)
            raise CliError("tasks_not_in_split", message, REFUSED,
                           extra={"invalid_tasks": [{"task_id": name, "error": _("not in {where}").format(where=where)} for name in outside]})
        chosen = [task for task in pool if task in picked]
    return chosen if limit is None else chosen[:limit]


async def dry_run(context: Context, args: argparse.Namespace, body: dict[str, Any]) -> Result:
    if args.split is None:
        raise usage(_("--dry-run needs --split"))
    benchmark = body["benchmark"]
    async with context.client() as client:
        if args.judge_model is not None:
            check_judge(await client.get("/v1/models", model=models.ListModelsResponse200), args.judge_model)
        split = await client.get("/v1/benchmarks/{name}/tasks", path={"name": benchmark["name"]}, query={"split": args.split, "version": benchmark.get("version")},
                                 model=models.ListBenchmarkTasksResponse200)
    chosen = select(list(split.tasks), args.tasks, args.limit, _("split {split}").format(split=args.split))
    trials = len(chosen) * args.attempts
    lines = [_("Benchmark {benchmark} v{version}, split {split}: {tasks} × {attempts} = {trials}, concurrency {concurrency}").format(
        benchmark=split.benchmark, version=split.version, split=split.split, concurrency=args.concurrency,
        tasks=ngettext("{count} task", "{count} tasks", len(chosen)).format(count=len(chosen)),
        attempts=ngettext("{count} attempt each", "{count} attempts each", args.attempts).format(count=args.attempts),
        trials=ngettext("{count} trial", "{count} trials", trials).format(count=trials))]
    lines.append({"nop": _("nop run: nothing works the tasks"), "oracle": _("oracle run: the reference solutions")}.get(body["type"], _("agent run")))
    if args.agent is not None:
        named_like_directory(context, args.agent)
        lines.append(_("Agent {agent} (a local path: uploaded as a candidate when submitted)").format(agent=args.agent) if local_harness(args.agent)
                     else _("Agent {agent} (resolved by the service when submitted)").format(agent=args.agent))
    if args.judge_model is not None:
        lines.append(_("Requested judge model: {model}. Whether the tasks use a judge is checked on submission.").format(model=args.judge_model))
    lines.append(_("Nothing submitted (--dry-run)"))
    return Result(data={"dry_run": True, "request": body, "version": split.version, "tasks": chosen, "trials": trials}, lines=lines, brief=str(trials))


async def _stored(context: Context, args: argparse.Namespace) -> None:
    """What is run is the benchmark as it is now: changes made here go first."""
    from ..comparison import directory
    from ..comparison_draft import source_of
    from .benchmark_policy import DATASET_NAME
    from .questions import settled
    root, name = directory(context.home), args.benchmark
    if not DATASET_NAME.match(name):  # With a version, that one is run.
        return
    await settled(context, name)
    if home := source_of(root, name).get("directory"):
        async with context.client() as client:
            await _has_materials(client, name, Path(home))


async def _has_materials(client: Client, name: str, home: Path) -> None:
    """A question written on this computer that comes with files is not run without them."""
    here = {path.parent.name for path in home.glob("*/environment") if any(one.is_file() for one in path.rglob("*"))}
    if not here:
        return
    there = (await client.get("/v1/benchmarks/{name}/questions", path={"name": name}))["questions"]
    if lacking := [one["name"] for one in there if one["name"] in here and not one["files"]]:
        raise CliError("materials_missing", _("The files of these questions are on this computer only: {tasks}. Send them first: se benchmark push {directory} --name {name} --version 0.1.0").format(
            tasks=_(", ").join(lacking), directory=home, name=name), REFUSED, extra={"tasks": lacking})


async def _whole(context: Context, args: argparse.Namespace) -> str | None:
    """The split of a benchmark that has one."""
    name, _at, version = args.benchmark.partition("@")
    async with context.client() as client:
        listed = (await client.get("/v1/benchmarks", model=models.ListBenchmarksResponse200)).benchmarks
    found = next((one for one in listed if one.name == name), None)
    if found is None or version and version not in (str(found.version), found.version_tag):  # The list has the default version's splits.
        return None
    splits = [split for split, item in found.splits.additional_properties.items() if item.count]
    return splits[0] if len(splits) == 1 else None


async def run_command(context: Context, args: argparse.Namespace) -> Result:
    from .local_run import combination, run_local, runs_here
    from .questions import left_out, made
    if runs_here(args):
        return await run_local(context, args)
    if context.settings.key:
        await _stored(context, args)
    body, own = request_of(args), args.model_source == "own"
    if own:
        context.out.progress(_("Your own model is used only by OpenCode in the cloud. Sandboxes and platform grading are charged by actual use."))
    if args.dry_run:
        args.split = args.split or await _whole(context, args)
        return await dry_run(context, args, body)
    shown, told = None, {}
    async with context.client() as client:
        if args.skill:
            body["harness"], shown = await _with_skill(context, client, args.skill, body["agent"]["name"])
        elif args.agent is not None:
            body["harness"], detected = await harness_of(context, client, args.agent, bridged=own)
            if args.type == "agent" and "name" not in body["agent"] and detected is not None:
                if detected == "unknown":
                    raise usage(_("nothing in {agent} shows which driver it is for; name one with --harness").format(agent=args.agent))
                if detected == "custom":
                    raise usage(_("this is a custom candidate; give its --entrypoint"))
                body["agent"]["name"] = detected
        if "@" not in args.benchmark:
            version = await made(client, args.benchmark) or {}
            told = {k: version[k] for k in ("left_out", "graded_as_before") if version.get(k)}
            for line in left_out(version):
                context.out.progress(line)
        run = await client.post("/v1/eval-runs", json=body, model=models.EvalRun)
        selected = run.manifest.judge_model_snapshot
        if args.judge_model is not None and selected != args.judge_model:
            raise CliError("judge_model_mismatch", _(
                "Run {run} was submitted but did not confirm judge {judge}. Check se eval status {run} before using its scores."
            ).format(run=run.eval_run_id, judge=args.judge_model), REFUSED,
                extra={"eval_run_id": run.eval_run_id, "requested_judge_model": args.judge_model, "judge_model_snapshot": selected})
        submitted = ngettext("Submitted run {run} (concurrency {concurrency}, {count} attempt per task)",
                             "Submitted run {run} (concurrency {concurrency}, {count} attempts per task)", args.attempts).format(
            run=run.eval_run_id, concurrency=args.concurrency, count=args.attempts)
        lines = [submitted]
        if run.type_ == "agent":
            what = combination(driver_name(run.agent), run.model if isinstance(run.model, str) else None, shown or args.agent, own)
            lines.append(ngettext("{count} question: {what}", "{count} questions: {what}", run.trials.total).format(count=run.trials.total, what=what))
        if not args.wait:
            follow = _("Follow its progress: se eval status {run} --watch").format(run=run.eval_run_id)
            return Result(data={"eval_run": run.to_dict(), **told}, lines=[*lines, *text.judge_lines(selected), follow], brief=run.eval_run_id)
        for line in lines:
            context.out.progress(line)
        progress_link(context, "eval_run", run.to_dict())
        with watching(run.eval_run_id):
            done = await watch(context, client, run.eval_run_id)
    result = ended(done, waited=True)
    result.data.update(told)
    if done.type_ == "agent" and done.settled and not done.holdout and done.trials.finished:
        await _column(context, done.eval_run_id, result)
    return result


async def _with_skill(context: Context, client: Client, skill: str, harness: str) -> tuple[str, str]:
    """The skill of this computer as a candidate, and what to show of it."""
    from ..comparison import directory
    from ..comparison_skill import package, remember
    with tempfile.TemporaryDirectory(prefix="se-skill-") as scratch:
        shown = package(harness, skill, Path(scratch), cwd=context.cwd, home=context.home, environ=context.environ)
        uploaded = await upload_candidate_path(client, Path(scratch))
    remember(directory(context.home), uploaded.candidate_id, shown)
    context.out.progress(_("Uploaded the skill {skill}").format(skill=shown))
    return uploaded.candidate_id, shown


async def _column(context: Context, run_id: str, result: Result) -> None:
    """A finished run in its table. The run is over and paid for whether that works or not."""
    from .table import signed_in
    from .table_runs import fill_table
    try:
        shown = await fill_table(context, [run_id], None, None, None, signed_in(context))
    except (CliError, ApiError, OSError) as error:
        result.data["table_error"] = str(error)
        result.lines.append(_("Its table could not be filled: {reason}. To try again: se table show {run}").format(reason=error, run=run_id))
        return
    result.data["table"] = shown.data
    result.lines = [line for line in result.lines if f"se table show {run_id}" not in line] + shown.lines


async def status_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        run = await client.get("/v1/eval-runs/{run_id}", path={"run_id": args.run_id}, model=models.EvalRun)
        if args.watch and not run.settled:
            progress_link(context, "eval_run", run.to_dict())
            with watching(run.eval_run_id):
                run = await watch(context, client, run.eval_run_id)
    result = ended(run, waited=args.watch)
    detail = _("  {type}, benchmark {benchmark}@{version} split {split}").format(type=run.type_, benchmark=run.benchmark, version=run.version, split=run.split)
    detail += _(" (held out)") if run.holdout else ""
    detail += _(", driver {driver}").format(driver=run.agent) + (_(", model {model}").format(model=run.model) if isinstance(run.model, str) else "")
    if isinstance(run.runtime, str):
        detail += _(", runtime {runtime}").format(runtime=run.runtime)
    if isinstance(run.harness, str):
        detail += _(", agent {agent}").format(agent=run.harness)
    result.lines.insert(1, detail)
    return result


async def trials_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        try:
            answer = await client.get("/v1/eval-runs/{run_id}/trials", path={"run_id": args.run_id}, model=models.ListEvalRunTrialsResponse200)
        except ApiError as error:
            if error.code != "held_out":
                raise
            run = await client.get("/v1/eval-runs/{run_id}", path={"run_id": args.run_id}, model=models.EvalRun)
            data = {"eval_run_id": run.eval_run_id, "held_out": True, "split": run.split, "state": run.state, "trials": run.trials.to_dict(), "rewards": run.rewards.to_dict()}
            return Result(data=data, lines=[text.held_out(run)], brief=text.rewards(run))
    # A task tried more than once (retries) is told apart by its trial id; otherwise its name is
    # enough, for se eval artifacts and se eval download take either.
    tasks = [trial.task for trial in answer.trials]
    repeated = len(set(tasks)) < len(tasks)
    rows, notes = [], []
    for trial in answer.trials:
        rewards = trial.rewards.additional_properties if trial.has_valid_reward and isinstance(trial.rewards, models.EvalTrialRewardsType0) else {}
        scored = text.score(rewards["reward"]) if list(rewards) == ["reward"] else "  ".join(f"{name} {text.score(value)}" for name, value in rewards.items()) or "-"
        shown = text.state(trial.state) + (f" · {trial.error_type}" if isinstance(trial.error_type, str) else "")
        amounts = trial.usage.to_dict() if isinstance(trial.usage, models.EvalTrialUsage) else {}
        charged = amounts.get("charged_credits")
        rows.append([trial.task, shown, scored, "-" if charged is None else f"{charged:.6f}", *([trial.trial_id] if repeated else [])])
        if trial.artifacts_error:
            notes.append(_("{task}: archiving failed: {error}").format(task=trial.task, error=trial.artifacts_error))
        elif trial.state == "finished" and trial.artifacts_state == "pending":
            notes.append(_("{task}: archiving files").format(task=trial.task))
    errors = sum(1 for trial in answer.trials if isinstance(trial.error_type, str))
    notes.append(ngettext("{count} trial in all, {errors} with errors", "{count} trials in all, {errors} with errors", len(answer.trials))
                 .format(count=len(answer.trials), errors=errors))
    headers = [_("Task"), _("State"), _("Score"), _("Model credits"), *([_("Trial")] if repeated else [])]
    table = Table(headers=headers, rows=rows, right=frozenset({2, 3}), notes=notes)
    return Result(data=answer.to_dict(), table=table, brief=str(len(answer.trials)))


async def list_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        answer = await client.get("/v1/eval-runs", query={"limit": args.limit}, model=models.ListEvalRunsResponse200)
    brief = " ".join(run.eval_run_id for run in answer.eval_runs)
    if not answer.eval_runs:
        return Result(data=answer.to_dict(), lines=[_("No runs yet")], brief=brief)
    rows = [[run.eval_run_id, text.state(run.state), run.type_, f"{run.benchmark}@{run.version}/{run.split}", f"{run.trials.finished}/{run.trials.total}",
             text.rewards(run), text.when(run.created_at)] for run in answer.eval_runs]
    table = Table(headers=[_("Run"), _("State"), _("Type"), _("Benchmark"), _("Finished"), _("Rewards"), _("Submitted")], rows=rows, right=frozenset({4}))
    return Result(data=answer.to_dict(), table=table, brief=brief)


async def cancel_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        answer = await client.post("/v1/eval-runs/{run_id}/cancel", path={"run_id": args.run_id}, model=models.CancelEvalRunResponse200)
    line = (_("Asked to cancel run {run} (now {state})") if answer.cancel_requested
            else _("Run {run} has already ended ({state}); nothing to cancel")).format(run=answer.eval_run_id, state=text.state(answer.state))
    return Result(data=answer.to_dict(), lines=[line], brief=answer.state)


async def candidate_command(context: Context, args: argparse.Namespace) -> Result:
    path = context.path(args.path)
    if not path.exists():
        raise invalid_input(_("{path} does not exist").format(path=args.path))
    async with context.client() as client:
        uploaded = await upload_candidate_path(client, path)
    lines = [ngettext("Candidate {candidate} ({count} file, sha256 {sha256}…), mounted at {path} at run time",
                      "Candidate {candidate} ({count} files, sha256 {sha256}…), mounted at {path} at run time", uploaded.file_count).format(
                 candidate=uploaded.candidate_id, count=uploaded.file_count, sha256=uploaded.sha256[:12], path=uploaded.mounted_at),
             _("  at the package root: {names}").format(names=_(", ").join(uploaded.top_level))]
    return Result(data=uploaded.to_dict(), lines=lines, brief=uploaded.candidate_id)

"""se eval run where the agent is one of this computer: it answers the questions of a saved table (comparison_local.py)."""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from superevolve_sdk import ApiError, download_dataset

from ..comparison import directory, versions
from ..comparison_answered import answered, described
from ..comparison_draft import source_of
from ..comparison_local import AT_ONCE, CUSTOM, LAUNCHERS, PATIENCE, answer, custom
from ..comparison_models import address_of
from ..comparison_rubrics import generate, rubrics
from ..comparison_scores import answers
from ..comparison_tasks import TASK, task_views
from ..comparison_workflow import workflow
from ..context import Context
from ..draft import _toml, hands_in
from ..errors import REFUSED, CliError, invalid_input, usage
from ..i18n import _, ngettext
from ..output import Result
from .ask_computer import ask_computer, can_ask
from .datasets import _unpack
from .table import signed_in, table

KINDS = {"claude": "claude-code", "codex": "codex", "opencode": "opencode", "workbuddy": "workbuddy"}


def runs_here(args: argparse.Namespace) -> bool:
    """Whether the agent is one of this computer. The person says whose model, which model, harness and skill; where that
    can run follows from it, and what cannot be is said before anything starts."""
    own = args.model_source == "own"
    if re.match(r"(platform|bridge)/", args.model or ""):
        raise usage(_("write the model's own name after -m, and whose it is with --model-source platform or own"))
    if args.harness == "workbuddy":
        if own:
            raise usage(_("WorkBuddy lets no other program use its account: leave out --model-source own, and name a model of the platform with -m"))
        return True
    if args.starts:
        return True
    if args.state_dir:
        raise usage(_("--state-dir goes with --command"))
    if not own:
        return False
    if args.agent is not None or args.type in ("nop", "oracle"):
        return False  # An agent of the workspace, answering with a model of this computer (se bridge).
    if args.harness in (None, "dsh"):
        raise usage(_("--model-source own needs --harness claude, codex, opencode or custom: DSH answers with the platform's models"))
    if args.harness == CUSTOM:
        raise usage(_("--harness custom needs --command to start your agent here, or --agent and --entrypoint for a package that runs in the cloud"))
    return True


def _checked(args: argparse.Namespace) -> float:
    """What such a run does not take is said, never dropped. Returns the seconds a question may take."""
    given = [flag for flag, value in (("--split", args.split), ("--type", args.type), ("--agent", args.agent), ("--entrypoint", args.entrypoint), ("--runtime", args.runtime),
                                      ("--judge-model", args.judge_model), ("--verifier-env", args.verifier_env), ("--attempts", args.attempts > 1), ("--no-wait", not args.wait)) if value]
    if given:
        raise usage(_("{flags} cannot be used with this harness and model source").format(flags=_(", ").join(given)))
    if args.starts and args.harness not in (None, CUSTOM):
        raise usage(_("--command goes with --harness custom"))
    from .runs import pairs
    told = pairs(args.ak, "--ak")
    limit = told.pop("deadline_sec", PATIENCE)
    if told or isinstance(limit, bool) or not isinstance(limit, (int, float)) or limit <= 0:
        raise usage(_("--ak takes deadline_sec only here: a number of seconds"))
    return float(limit)


@dataclass
class Packages:
    """What the questions come with besides their words."""
    materials: dict[str, Path] = field(default_factory=dict)
    standing: dict[str, str] = field(default_factory=dict)  # The folder a question names, which the session's own stands for.
    built: list[str] = field(default_factory=list)  # They need an image of their own.
    hands_in: dict[str, list[str]] = field(default_factory=dict)  # The files each is answered with, none for a reply.


async def _with_files(context: Context, task: str) -> bool:
    """Whether a question of it comes with files."""
    try:
        async with context.client() as client:
            return any(one["files"] for one in (await client.get("/v1/benchmarks/{name}/questions", path={"name": task}))["questions"])
    except ApiError as error:
        if error.status != 404:
            raise
        return False


async def _packages(context: Context, root: Path, task: str, plan: dict, scratch: Path) -> Packages:
    """From the directory the table was read from, else from the benchmark."""
    found, known = Packages(hands_in={one["id"]: one["hands_in"] for one in plan.get("questions", []) if "hands_in" in one}), source_of(root, task)
    home = Path(known["directory"]) if known and Path(known["directory"]).is_dir() else None
    if home is None and signed_in(context) and await _with_files(context, task):
        async with context.client() as client:
            await download_dataset(client, task, scratch / "dataset.tar.gz")
        _unpack(scratch / "dataset.tar.gz", home := scratch / "tasks", task)
    for place in (path.parent for path in (home.glob("*/task.toml") if home else ())):
        settings = _toml(place / "task.toml").get("environment")
        settings = settings if isinstance(settings, dict) else {}
        if (place / "environment").is_dir():
            found.materials[place.name] = place / "environment"
        if (names := hands_in(place)[0]) is not None:
            found.hands_in[place.name] = names
        found.standing[place.name] = str(settings.get("workdir") or "/app")
        if (place / "environment" / "Dockerfile").exists() or "docker_image" in settings:
            found.built.append(place.name)
    return found


def _with_criteria(context: Context, root: Path, task: str) -> dict[str, dict] | None:
    """The questions SuperEval has criteria of; None when it cannot be asked."""
    place = signed_in(context)
    if not place:
        return None
    try:
        with httpx.Client(timeout=30) as client:
            written = rubrics(place, task, client)
    except (httpx.HTTPError, ValueError, KeyError):
        return None
    return {key: one for key, one in written.items() if one["state"] == "done"}


def _not_scored(task: str) -> str:
    return _("Not scored: the questions have no criteria yet. Run se table criteria {task}, then se table score {task}").format(task=task)


async def _scored(context: Context, root: Path, task: str, view: str, criteria: dict[str, dict] | None, result: Result) -> None:
    """The new column on the same criteria as every other. Its answers are kept whether that works or not."""
    judged = {path: body for path, body in (answers(root, task, view, "after") or {}).items() if path.split("/")[0] in (criteria or {})}
    if not judged:
        result.data["scores_reason"] = "no_criteria"
        result.lines.append(_not_scored(task))
        return
    context.out.progress(ngettext("Scoring {count} answer", "Scoring {count} answers", len(judged)).format(count=len(judged)))
    count, reason, _code = await generate(signed_in(context), task, judged)
    result.data["scores"] = count
    if count["stalled"]:
        result.data["scores_reason"] = reason
        result.lines.append(_("{count} answers were not scored: {reason}. Run se table score {task} to go on").format(count=count["stalled"], reason=reason, task=task))


def combination(harness: str, model: str | None, skill: str | None, own: bool) -> str:
    """What is measured and whose money it takes, in one line."""
    return _("{harness}, {model}, {skill}; {pays}").format(
        harness=harness, model=model or _("its own default model"), skill=Path(skill).name if skill else _("no skill"),
        pays=_("your own account pays for the model") if own else _("charged to your SuperEvolve credits"))


async def _asked(context: Context, args: argparse.Namespace, task: str, chosen: list[str], *, everything: bool) -> Result:
    """The person's computer runs it; the table comes back with what its agent answered and the scores."""
    told = combination(args.harness, args.model, args.skill, True)
    if args.dry_run:
        return Result(data={"dry_run": True, "task_id": task, "harness": args.harness, "model": args.model, "model_source": args.model_source, "skill": args.skill, "tasks": chosen, "trials": len(chosen)},
                      lines=[ngettext("{count} question: {what}", "{count} questions: {what}", len(chosen)).format(count=len(chosen), what=told), _("Nothing started (--dry-run)")], brief=str(len(chosen)))
    run = await ask_computer(context, args, task, None if everything else chosen)
    result = await table(context, argparse.Namespace(source=[], task=task, title=None, labels=None, skill=None, change=None, scope=None, questions=False, redraft=False, row=None))
    result.data.update(computer=run["computer"], run_id=run["id"], **({"note": run["note"]} if run.get("note") else {}))
    if await asyncio.to_thread(_with_criteria, context, directory(context.home), task) == {}:
        result.data["scores_reason"] = "no_criteria"
        result.lines.append(_not_scored(task))
    return result


async def run_local(context: Context, args: argparse.Namespace) -> Result:
    """Reads the questions, has the agent answer them, adds its answers as a column and has them scored."""
    patience, root, own = _checked(args), directory(context.home), args.model_source == "own"
    asks = bool(context.environ.get("SE_SESSION_ID"))
    if asks and not can_ask(args):  # After the check: the command handed to the person has to run.
        raise CliError("own_computer", _("This runs on the person's own computer, and this conversation is in the cloud: ask them to run the same command there"), REFUSED)
    task, _at, wanted = args.benchmark.partition("@")
    saved = task_views(versions(root), task) if TASK.fullmatch(task) else []
    plain = {"source": [], "task": task, "title": None, "labels": None, "skill": None, "change": None, "scope": None, "questions": False, "redraft": False, "row": None}
    try:
        questions = (await table(context, argparse.Namespace(**{**plain, "questions": True}))).data["questions"]
    except Exception as error:
        if saved or getattr(error, "code", "") != "invalid_input":
            raise
        raise invalid_input(_("There is no table named {task} on this computer or in your workspace. Make one with se benchmark preview or se table show").format(task=task)) from error
    saved = task_views(versions(root), task)
    plan = workflow(root, task, saved) or {}
    if wanted:
        raise invalid_input(_("On this computer {task} is run as it is now: leave out the version").format(task=task))
    from .runs import select
    chosen = select([one["case"] for one in questions], args.tasks, args.limit, _("table {task}").format(task=task))
    if asks:
        return await _asked(context, args, task, chosen, everything=len(chosen) == len(questions))
    questions = [one for one in questions if one["case"] in chosen]
    launcher = custom(args.starts, context.cwd, args.state_dir or [], context.home) if args.starts else LAUNCHERS[KINDS[args.harness]]
    told = combination(launcher.reads.label, args.model, args.skill, own)
    with tempfile.TemporaryDirectory(prefix="se-run-", ignore_cleanup_errors=True) as place:
        scratch = Path(place).resolve()
        work = scratch / "work"
        work.mkdir()
        criteria = await asyncio.to_thread(_with_criteria, context, root, task)
        packages = await _packages(context, root, task, plan, scratch)
        # A script that judges a question needs the platform's environment; the answer does not, and criteria can score it.
        special = [case for case in chosen if case in packages.built]
        if special:
            raise CliError("needs_environment", _("These questions are run in an environment of their own, which this harness and model source cannot do: {tasks}. "
                                                  "Use --model-source platform with claude, codex, opencode or dsh, or name other questions with --tasks").format(tasks=_(", ").join(special)), REFUSED, extra={"tasks": special})
        started = ngettext("{count} question: {what}", "{count} questions: {what}", len(chosen)).format(count=len(chosen), what=told)
        if args.dry_run:
            return Result(data={"dry_run": True, "task_id": task, "harness": args.harness or CUSTOM, "model": args.model, "model_source": args.model_source, "skill": args.skill, "tasks": chosen, "trials": len(chosen)},
                          lines=[started, _("Nothing started (--dry-run)")], brief=str(len(chosen)))
        # Nothing is spent on answers the table could not take.
        answered(root, task, saved, {"run": dict.fromkeys(("id", "prompt", "model", "harness"), "check"), "answers": [{"case": questions[0]["case"], "reply": "check"}]})
        models = None
        if not own:
            context.client()  # Says how to sign in when there is no address or key.
            settings = context.settings
            models = (context.environ.get("SE_MODEL_URL") or address_of(settings.api or ""), settings.key or "")
        context.out.progress(started + _(". Keep this computer on until it is done"))
        questions = [{**one, "task": one["task"] + "\n\n" + _("(Your current directory stands for {folder}: read and write the files of this task here.)").format(folder=folder)}
                     if (folder := packages.standing.get(one["case"], "/app")) + "/" in one["task"] else one for one in questions]
        value, failed = await answer(launcher, questions, work, home=context.home, cwd=context.cwd, environ=context.environ, skill=args.skill, model=args.model, paired=described(root, task, saved),
                                      tell=context.out.progress, patience=patience, models=models, at_once=args.concurrency or AT_ONCE, materials=packages.materials, hands_in=packages.hands_in)
        if own:
            value["run"]["model"] = _("{model} (own)").format(model=value["run"]["model"])
        (work / "answers.json").write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        result = await table(context, argparse.Namespace(**{**plain, "source": [str(work / "answers.json")]}))
    result.data.update(run=value["run"], answered=len(value["answers"]), **({"failed": failed} if failed else {}))
    await _scored(context, root, task, result.data["view_id"], criteria, result)
    return result

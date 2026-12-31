"""se eval run TASK --local: an agent of this computer answers the questions of a saved table (comparison_local.py)."""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from ..comparison import directory, versions
from ..comparison_answered import answered, described
from ..comparison_local import AT_ONCE, CUSTOM, LAUNCHERS, PATIENCE, answer, custom
from ..comparison_models import address_of
from ..comparison_tasks import TASK, task_views
from ..context import Context
from ..errors import invalid_input, usage
from ..i18n import _
from ..output import Result
from .runs import pairs, select
from .table import table

KINDS = {"claude": "claude-code", "codex": "codex", "opencode": "opencode", "workbuddy": "workbuddy"}
PLATFORM = "platform/"


def only_local(args: argparse.Namespace) -> None:
    given = [flag for flag, value in (("--skill", args.skill), ("--command", args.starts), ("--state-dir", args.state_dir), ("--driver workbuddy", args.driver == "workbuddy")) if value]
    if given:
        raise usage(_("{flags} go with --local").format(flags=_(", ").join(given)))
    if (args.model or "").startswith(PLATFORM):
        raise usage(_("platform/ goes with --local: a run in the cloud uses the platform's models as they are named"))


def _checked(args: argparse.Namespace) -> float:
    """What a run in the cloud takes and one here does not is said, never dropped. Returns the seconds a question may take."""
    cloud = [flag for flag, value in (("--split", args.split), ("--type", args.type), ("--agent", args.agent), ("--entrypoint", args.entrypoint), ("--runtime", args.runtime),
                                      ("--judge-model", args.judge_model), ("--verifier-env", args.verifier_env), ("--attempts", args.attempts > 1), ("--no-wait", not args.wait)) if value]
    if cloud:
        raise usage(_("{flags} do not go with --local").format(flags=_(", ").join(cloud)))
    if args.driver not in (*KINDS, CUSTOM):
        raise usage(_("--local needs --driver claude, codex, opencode, workbuddy or custom"))
    if bool(args.starts) != (args.driver == CUSTOM) or args.state_dir and not args.starts:
        raise usage(_("--driver custom needs --command, and --command and --state-dir go with it only"))
    if (args.model or "").startswith("bridge/"):
        raise usage(_("bridge/ takes a model of this computer to the cloud. With --local the agent uses the models it is set up with"))
    told = pairs(args.ak, "--ak")
    limit = told.pop("deadline_sec", PATIENCE)
    if told or isinstance(limit, bool) or not isinstance(limit, (int, float)) or limit <= 0:
        raise usage(_("With --local, --ak takes deadline_sec only: a number of seconds"))
    return float(limit)


async def run_local(context: Context, args: argparse.Namespace) -> Result:
    """Reads the questions, has the agent answer them, and adds its answers, each step as anyone else would."""
    patience, root, task = _checked(args), directory(context.home), args.benchmark
    saved = task_views(versions(root), task) if TASK.fullmatch(task) else []
    plain = {"source": [], "task": task, "title": None, "labels": None, "skill": None, "change": None, "scope": None, "questions": False, "redraft": False}
    try:
        questions = (await table(context, argparse.Namespace(**{**plain, "questions": True}))).data["questions"]
    except Exception as error:
        if saved or getattr(error, "code", "") != "invalid_input":
            raise
        raise invalid_input(_("--local answers the questions of a saved table, and there is none named {task}. Make one with se eval table; a benchmark runs in the cloud, without --local").format(task=task)) from error
    chosen = select([one["case"] for one in questions], args.tasks, args.limit, _("table {task}").format(task=task))
    questions, saved = [one for one in questions if one["case"] in chosen], task_views(versions(root), task)
    launcher = custom(args.starts, context.cwd, args.state_dir or [], context.home) if args.starts else LAUNCHERS[KINDS[args.driver]]
    model, lent = (args.model or "").removeprefix(PLATFORM) or None, launcher.borrows or (args.model or "").startswith(PLATFORM)
    if args.dry_run:
        return Result(data={"dry_run": True, "local": True, "task_id": task, "driver": args.driver, "model": model, "platform_model": lent, "skill": args.skill, "tasks": chosen, "trials": len(chosen)},
                      lines=[_("{agent} would answer {count} questions, each in a session of its own. Nothing started (--dry-run)").format(agent=launcher.reads.label, count=len(chosen))],
                      brief=str(len(chosen)))
    # Nothing is spent on answers the table could not take.
    answered(root, task, saved, {"run": dict.fromkeys(("id", "prompt", "model", "harness"), "check"), "answers": [{"case": questions[0]["case"], "reply": "check"}]})
    models = None
    if lent:
        context.client()  # Says how to sign in when there is no address or key.
        settings = context.settings
        models = (context.environ.get("SE_MODEL_URL") or address_of(settings.api or ""), settings.key or "")
    with tempfile.TemporaryDirectory(prefix="se-run-", ignore_cleanup_errors=True) as place:
        work = Path(place).resolve()
        value, failed = await answer(launcher, questions, work, home=context.home, cwd=context.cwd, environ=context.environ, skill=args.skill, model=model,
                                      paired=described(root, task, saved), tell=context.out.progress, patience=patience, models=models, at_once=args.concurrency or AT_ONCE)
        (work / "answers.json").write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        result = await table(context, argparse.Namespace(**{**plain, "source": [str(work / "answers.json")]}))
    result.data.update(run=value["run"], answered=len(value["answers"]), **({"failed": failed} if failed else {}))
    return result

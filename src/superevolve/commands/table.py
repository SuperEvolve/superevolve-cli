"""Read an already paired comparison. No account or evaluation required; a table its member rates is kept
in the workspace of the account signed in."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import re
from collections.abc import Awaitable, Callable
from pathlib import Path

import httpx

from .. import side_panel
from ..comparison import (
    artifacts,
    association,
    attach,
    directory,
    identity,
    pair_answers,
    read,
    redraft,
    relate,
    save,
    snapshot,
    versions,
)
from ..comparison_answered import answered, is_answers, newest
from ..comparison_answered import asked as asked_alone
from ..comparison_answers import SOON, confirmed, sync
from ..comparison_check import settle, to_check, told_runs
from ..comparison_contents import contents
from ..comparison_criteria import every_answer, rows_of
from ..comparison_files import names
from ..comparison_outputs import attach_files
from ..comparison_outputs import count as count_files
from ..comparison_ratings import rated
from ..comparison_rubrics import asked, generate, rubrics
from ..comparison_scores import standing
from ..comparison_store import AT_ONCE, bring_together
from ..comparison_sync import remote
from ..comparison_tasks import (
    SCOPES,
    TASK,
    link_task,
    task_info,
    task_views,
    validate_task,
)
from ..comparison_titles import single_title
from ..comparison_work import carry, carry_all
from ..comparison_workflow import save_workflow, workflow
from ..context import Context
from ..errors import CliError, invalid_input
from ..i18n import _
from ..output import Result
from .criteria_edit import edit_criteria
from .table_cell import RATES, SIDES, edit, put_back
from .table_runs import fill_table

RUN = re.compile(r"evr_[0-9A-Za-z]+")
SCENARIO = re.compile(r"scen-[0-9a-f]+")


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    """se table: what a person does to a task's table. What fills it (se benchmark, se eval run, se evolve) stays where it is."""
    actions = subcommands.add_parser("table", parents=[common], help=_("the table of a task: read its answers and scores, rate them, set the standard answers and criteria, and score")).add_subparsers(
        dest="action", metavar=_("<action>"), required=True)
    _show(actions, common, "show", help=_("open the table of a task: what was asked, the standard answer, the actual answers, criteria and scores"))
    _review(actions, common, help=_("go over one row of a task's table: read its answers, rate one, or have a bad standard answer rewritten"))
    _criteria(actions, common, help=_("have SuperEval write the criteria of a task's table from its confirmed standard answers, print them, or change one and score again what it touches"))
    _score(actions, common, help=_("have SuperEval score the answers of a task's table on its criteria; charged to your account"))


def register_table(actions: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    """How 0.6 and earlier called them. They work for one more version and are not listed."""
    _show(actions, common, "table").set_defaults(moved="se table show")
    _score(actions, common).set_defaults(moved="se table score")


def register_review(actions: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    _review(actions, common).set_defaults(moved="se table review")
    _criteria(actions, common).set_defaults(moved="se table criteria")


def _show(actions: argparse._SubParsersAction, common: argparse.ArgumentParser, name: str, **more: str) -> argparse.ArgumentParser:
    area = actions.add_parser(name, parents=[common], description=_(
        "One table per task, whatever fills it. SOURCE is one or two evaluation runs, an evolution scenario (each version it kept is a column), the id of a saved task, or a local JSON file: a table, or what to add to the one of --task. "
        "Two files or directories are two sets of answers to pair. Without a source, the latest table opens."), **more)
    area.add_argument("source", nargs="*", metavar="SOURCE", help=_("RUN [RUN], SCENARIO, TASK, FILE, - for stdin, or BEFORE AFTER"))
    area.add_argument("--task", help=_("the id to save the table under, or whose table to add to"))
    area.add_argument("--title", help=_("the title of a new table"))
    area.add_argument("--labels", nargs=2, metavar=("LEFT", "RIGHT"), help=_("names for the two answer columns"))
    area.add_argument("--skill", action="append", help=_("link the table to a skill, or open that skill's history without a source"))
    area.add_argument("--change", help=_("what changed between the two sets of answers"))
    area.add_argument("--scope", choices=SCOPES, help=_("mark validation cases for the same table or keep grading audits in history"))
    area.add_argument("--questions", action="store_true", help=_("only print the questions of a saved table, without any answer: for an agent that is to answer them"))
    area.add_argument("--redraft", action="store_true", help=_("correct or extend a table of the same runs: the earlier draft is set aside"))
    area.add_argument("--row", metavar="ROWS", help=_("of a saved table, print only these rows, such as 2, 1,3-5 or all, with every answer in full"))
    area.set_defaults(handler=renamed(table))
    return area


def _score(actions: argparse._SubParsersAction, common: argparse.ArgumentParser, **more: str) -> argparse.ArgumentParser:
    score = actions.add_parser("score", parents=[common], **more)
    score.add_argument("task", metavar="TASK")
    score.add_argument("-m", "--model", help=_("the model that scores; the platform's default when left out (see se models)"))
    score.set_defaults(handler=renamed(score_command))
    return score


def _review(actions: argparse._SubParsersAction, common: argparse.ArgumentParser, **more: str) -> argparse.ArgumentParser:
    review = actions.add_parser("review", parents=[common], **more)
    review.add_argument("task", metavar="TASK")
    review.add_argument("row", metavar="ROW", help=_("the number of the row, from 1; several or all with --use approved, such as 1,3-5"))
    review.add_argument("--side", choices=SIDES, default="standard", help=_("the cell to act on, the standard one by default"))
    review.add_argument("--rate", choices=RATES, help=_("rate the cell; none takes a rating back"))
    review.add_argument("--reason", metavar="TEXT", help=_("what is wrong with an answer rated bad"))
    review.add_argument("--use", metavar="ANSWER", help=_("put an answer of the row's history back as the standard one: its id, or approved for the last one rated good"))
    review.add_argument("--regenerate", action="store_true", help=_("have SuperEval write another answer in place of the bad standard one"))
    review.set_defaults(handler=renamed(review_command))
    return review


def _criteria(actions: argparse._SubParsersAction, common: argparse.ArgumentParser, **more: str) -> argparse.ArgumentParser:
    criteria = actions.add_parser("criteria", parents=[common], **more)
    criteria.add_argument("task", metavar="TASK")
    criteria.add_argument("-m", "--model", help=_("the model that writes them; the platform's default when left out (see se models)"))
    criteria.add_argument("--row", metavar="ROWS", help=_("only these rows, such as 2, 1,3-5 or all: print their criteria, or change one. A change without it is made in every row it fits"))
    which = criteria.add_mutually_exclusive_group()
    which.add_argument("--add", metavar="TEXT", help=_("add a criterion and score the answers shown on it"))
    which.add_argument("--change", metavar="CRITERION", help=_("reword a criterion, named by its number in the row or by its words; give --to"))
    which.add_argument("--remove", metavar="CRITERION", help=_("take a criterion out, named the same way"))
    criteria.add_argument("--to", metavar="TEXT", help=_("what the criterion of --change is to say"))
    criteria.set_defaults(handler=renamed(criteria_command))
    return criteria


def renamed(handler: Callable[[Context, argparse.Namespace], Awaitable[Result]]) -> Callable[[Context, argparse.Namespace], Awaitable[Result]]:
    async def told(context: Context, args: argparse.Namespace) -> Result:
        if now := getattr(args, "moved", None):
            context.out.notice("command_renamed", _("This command is now {command}. The old name goes away in the next version.").format(command=now))
        return await handler(context, args)
    return told


async def review_command(context: Context, args: argparse.Namespace) -> Result:
    if args.use == "approved":
        if args.side != "standard" or args.rate or args.reason or args.regenerate:
            raise invalid_input(_("Do one thing to a cell at a time. --use and --regenerate are for the standard column."))
        return await put_back(directory(context.home), args.task, signed_in(context), args.row)
    if not args.row.isdecimal():
        raise invalid_input(_("One row at a time, by its number; several rows go with --use approved only"))
    return await edit(directory(context.home), args.task, signed_in(context), int(args.row), args.side, rating=args.rate, reason=args.reason, use=args.use, regenerate=args.regenerate)


async def criteria_command(context: Context, args: argparse.Namespace) -> Result:
    changes = args.add is not None or args.change is not None or args.remove is not None
    if (args.change is None) != (args.to is None):
        raise invalid_input(_("--change says which criterion, --to what it is to say: give both"))
    if args.row or changes:
        if args.model and not changes:
            raise invalid_input(_("Printing the criteria of a row asks no model"))
        return await edit_criteria(context, directory(context.home), args.task, signed_in(context), args.row, add=args.add, was=args.change or args.remove, to=args.to, model=args.model)
    return await write_rubrics(context, directory(context.home), args.task, args.model)


async def score_command(context: Context, args: argparse.Namespace) -> Result:
    return await write_rubrics(context, directory(context.home), args.task, args.model, scored=True)


def signed_in(context: Context) -> dict[str, str]:
    with contextlib.suppress(CliError):  # Comparing works without signing in too.
        return remote(context.settings, context.environ)
    return {}


async def have(context: Context, root: Path, task: str) -> None:
    """Have the table of this name here as the workspace has it, if there is one."""
    if TASK.fullmatch(task):
        await asyncio.to_thread(bring_together, root, task, signed_in(context), most=AT_ONCE)


async def latest(context: Context, root: Path) -> str | None:
    """The table of the workspace changed last. Signed out, the tables kept on this computer before are looked at instead."""
    if place := signed_in(context):
        with httpx.Client() as client:
            return next((one["task_id"] for one in await asyncio.to_thread(names, place, client)), None)
    carry_all(root)
    return None


async def write_rubrics(context: Context, root: Path, task: str, model: str | None, scored: bool = False) -> Result:
    """Opens the table first: it shows each question as SuperEval gets to it."""
    validate_task(task)
    await have(context, root, task)
    questions = asked(root, task)
    plan = workflow(root, task, task_views(versions(root), task)) if questions else None
    page = read(root, plan["source"]) if plan else None
    actual = None
    if plan and questions and scored:  # The standard answers first: what they do not meet changes the criteria the others are scored on.
        questions, actual = every_answer(root, task, plan["source"])
    if not questions or not page:
        raise invalid_input(_("No saved comparisons for this task"))
    if not scored:
        questions = confirmed(root, task, questions)
        if not questions:
            raise invalid_input(_("Every question needs a standard or expected answer rated good first: criteria are written from it"))
    place = signed_in(context)
    if not place:
        raise invalid_input(_("Run se login first: SuperEval writes the criteria"))
    result = Result(data={"task_id": task})
    side_panel.open_comparison(context, result, page, place=place)
    count, reason, _code = await generate(place, task, questions, model=model or None)
    if actual:
        more, late, _code = await generate(place, task, actual, model=model or None)
        count, reason = {k: count[k] + more[k] for k in count}, late or reason
    elif not scored and count["done"] and (held := standing(root, task)):
        await generate(place, task, held, model=model or None)
    if not count["done"] and not count["writing"]:
        if scored:
            with contextlib.suppress(httpx.HTTPError, ValueError, KeyError), httpx.Client(timeout=30) as client:
                if not any(one["state"] == "done" for one in rubrics(place, task, client).values()):
                    reason = _("the questions have no criteria yet. Run se table criteria {task} first, then this command again. Do not score them another way").format(task=task)
        raise CliError("scores_failed" if scored else "rubrics_failed", (_("SuperEval scored no answer: {reason}") if scored else _("SuperEval wrote no criteria: {reason}")).format(reason=reason), 2)
    result.data.update({"scores" if scored else "rubrics": count}, **({"reason": reason} if count["stalled"] else {}))
    result.brief = str(count["done"])
    return result


def adds_to(value: object) -> str | None:
    """Which part of a saved table a JSON file has, told by its own keys; None for a table of its own."""
    if not isinstance(value, dict):
        return None
    if "source" in value:
        return "workflow"
    rows = value.get("rows", [])
    named = isinstance(rows, list) and all(isinstance(row, dict) and "original" not in row and ("case" in row or "row" in row) for row in rows)
    return "contents" if named and "columns" not in value else None


async def table(context: Context, args: argparse.Namespace) -> Result:
    root, given = directory(context.home), list(args.source)
    if len(given) > 2:
        raise invalid_input(_("A table takes at most two sources"))
    here = [one == "-" or context.path(one).exists() for one in given]
    if len(given) == 1 and TASK.fullmatch(given[0]) and context.path(given[0]).is_dir():  # The directory a benchmark was pushed from has its name.
        here = [False]
    if given and not any(here) and all(RUN.fullmatch(one) for one in given):
        if args.skill or args.change or args.scope or args.redraft:
            raise invalid_input(_("The table of evaluation runs takes --task, --title and --labels only"))
        single_title(args.title, *(args.labels or []))
        return await fill_table(context, given, args.task, args.title, args.labels, signed_in(context))
    if len(given) == 1 and not here[0] and SCENARIO.fullmatch(given[0]):
        from .evolve_table import fill_versions
        if args.task or args.title or args.labels or args.skill or args.change or args.scope or args.redraft:
            raise invalid_input(_("The table of an evolution takes no other option"))
        return await fill_versions(context, given[0], signed_in(context))
    if len(given) == 1 and not here[0]:
        if args.task or not TASK.fullmatch(given[0]):
            raise invalid_input(_("No such file, evaluation run or saved task: {source}").format(source=given[0]))
        args.task = given.pop()
    if not given and args.task is None and not (args.skill or args.change or args.title or args.labels or args.scope or args.redraft or args.questions or args.row):
        args.task = await latest(context, root)
    file, after = (*given, None, None)[:2]
    value, part = None, None
    if file and not after:
        try:
            value = json.loads(context.stdin.read() if file == "-" else context.path(file).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as error:
            raise invalid_input(_("Cannot open or save local comparison: {error}").format(error=error)) from error
        part = None if is_answers(value) else adds_to(value)
    own = is_answers(value)
    if own and (not args.task or args.skill or args.change or args.title or args.labels or args.scope):
        raise invalid_input(_("Answers go into a saved table: say which with --task"))
    if args.questions and (file or not args.task or args.skill or args.change or args.title or args.labels or args.scope or args.redraft):
        raise invalid_input(_("--questions goes with the id of a saved table only"))
    if part:
        if not args.task:
            raise invalid_input(_("This file adds to a saved table: say which with --task"))
        if args.skill or args.change or args.title or args.labels or args.scope or args.redraft:
            raise invalid_input(_("A file that adds to a saved table goes with --task only"))
    if args.row and (file or args.skill or args.questions):
        raise invalid_input(_("--row goes with the id of a saved table only"))
    if args.redraft and not (value is not None and args.task):
        raise invalid_input(_("Use --redraft with a file and --task"))
    if (args.scope and not (args.task and file)) or (args.task and file is None and args.skill):
        raise invalid_input(_("Use --scope with a file and --task. Reopen by task or by skill separately."))
    reached, told = None, {}
    if args.task is not None:
        validate_task(args.task)
        if place := signed_in(context):
            reached = await asyncio.to_thread(bring_together, root, args.task, place, most=AT_ONCE, told=told) is not False
            if reached:
                with httpx.Client(timeout=SOON) as client:
                    await asyncio.to_thread(sync, root, args.task, place, client)
        else:
            carry(root, args.task)
    saved = task_views(versions(root), args.task) if args.task is not None else []
    if args.questions:
        found = asked_alone(root, args.task, saved)
        return Result(data={"task_id": args.task, "questions": found, **({"workspace_reached": False, **told} if reached is False else {})},
                      lines=[f"{one['case']}\n{one['task']}\n" for one in found], brief=str(len(found)))
    if not after and (args.labels or args.title and not (file and args.task)):
        raise invalid_input(_("--title and --labels require two answer sets"))
    if file is None and args.skill:
        if args.change or len(args.skill) != 1:
            raise invalid_input(_("Open one skill without a file or a change"))
        name = association(args.skill, None)["skills"][0]
        result = Result(data={"skill": name, "local": True}, brief=name)
        side_panel.open_comparison(context, result, "", skill=name)
        return result
    if file is None and args.change:
        raise invalid_input(_("A change needs a comparison and a skill"))
    plan, beside = None, None
    try:
        if own:
            page, count, beside = answered(root, args.task, saved, value)
            value = json.loads(page)
        if file is None or part:
            if args.task and not saved:
                raise invalid_input(_("No saved comparisons for this task"))
            history = saved if args.task else versions(root)
            if not args.task and history and history[0].get("task_id"):
                history = task_views(history, history[0]["task_id"])
            if part == "workflow":
                save_workflow(root, args.task, value, history)
            if part == "contents":
                home = workflow(root, args.task, history)
                view = value.get("view")
                if view is not None and view not in [v["id"] for v in history]:
                    raise invalid_input(_("The view is not one of this task"))
                view = view or (home["source"] if home else history[0]["id"])
                attach_files(root, view, value, context.cwd if file == "-" else context.path(file).parent)
                history = sorted(history, key=lambda v: v["id"] != view)  # Open the table the files were put in.
            plan = workflow(root, history[0]["task_id"], history) if history and history[0].get("task_id") else None
            page = read(root, plan["source"] if plan and part != "contents" else history[0]["id"]) if history else None
            if not page:
                raise invalid_input(_("No saved comparisons. Open a JSON file with se table show FILE first."))
            count = len(json.loads(page)["rows"])
        else:
            if after:
                value = pair_answers(context.path(file), context.path(after), args.title, args.labels)
            if isinstance(value, dict) and not own:
                columns = value.get("columns")
                single_title(args.title, value.get("title"), *(columns if isinstance(columns, list) else []))
            made = told_runs(root, saved, value) if args.task and (args.scope or "main") == "main" and isinstance(value, dict) and not own else []
            page, count = snapshot(value)
            detail = artifacts(value)
            skills = args.skill or value.get("skills")
            change = args.change or value.get("change")
            info = association(skills, change) if skills is not None or change is not None else None
            scope = args.scope or "main"
            if args.task:
                task_title = saved[0]["title"] if saved else args.title or json.loads(page)["title"]
                if not task_title.strip():
                    raise invalid_input(_("Invalid comparison task"))
            if args.redraft:
                redraft(root, page, args.task, scope)
            save(root, page, task=args.task, scope=scope)
            if args.task:
                link_task(root, page, args.task, task_title, scope)
            if made:
                attach_files(root, identity(page), {"runs": made}, context.cwd)
            if beside:
                attach_files(root, identity(page), beside, context.cwd if file == "-" else context.path(file).parent)
                newest(root, args.task, task_views(versions(root), args.task), identity(page))
            if detail:
                attach(root, page, detail)
            if info:
                relate(root, page, info)
    except (OSError, ValueError) as error:
        raise invalid_input(_("Cannot open or save local comparison: {error}").format(error=error)) from error
    result = Result(data={"rows": count, "local": True}, brief=str(count))
    if membership := task_info(root, identity(page)):
        result.data.update({key: membership[key] for key in ("task_id", "title", "scope")})
        result.data["view_id"] = identity(page)
        if membership["scope"] != "audit":
            views = saved if (file is None or part) and saved else task_views(versions(root), membership["task_id"])
            view = next(v for v in views if v["id"] == identity(page))
            if view.get("case_keys"):
                result.data.update(rows=view["table_count"], snapshot_rows=count)
            if file is not None and not part:
                plan = workflow(root, membership["task_id"], views)
            if plan:
                result.data["source_view"] = plan["source"]
                result.data["history_rows"] = view.get("table_count", count)
                result.data.update(rows=count, workflow_id=plan["revision"],
                                   preferences=len(plan.get("preferences", [])), questions=len(plan.get("questions", [])),
                                   results=len(plan.get("results", [])), candidates=len(plan.get("candidates", [])),
                                   acceptance=len(plan.get("acceptance", [])))
    if "task_id" in result.data:
        result.data["files"] = count_files(root, identity(page), len(json.loads(page)["rows"]))
        result.data.update(to_check(root, identity(page)), **settle(root, identity(page)))
    if file is None and "task_id" in result.data:
        full = json.loads(page)
        picked = rows_of(args.row, len(full["rows"])) if args.row else None
        result.data["table"] = await asyncio.to_thread(contents, root, result.data["task_id"], identity(page), full, signed_in(context), picked)
    if (task := result.data.get("task_id")) and (opinions := rated(root, task)):
        result.data["ratings"] = opinions
    if reached is False:
        result.data.update(workspace_reached=False, **told)
    if (file is not None and "task_id" in result.data and reached is not False and (place := signed_in(context))
            and await asyncio.to_thread(bring_together, root, result.data["task_id"], place, most=None if own else AT_ONCE, told=told) is False):
        result.data.update(workspace_reached=False, **told)
    # Only a table of a task is kept in the workspace: the page of any other is not given the account.
    try:
        side_panel.hand_over(context, result, page, place=signed_in(context) if "task_id" in result.data else None)
    except CliError as error:
        if not own or error.code != "panel_unavailable":
            raise
        result.data["page"] = "unavailable"  # An agent's sandbox may not serve a page. What it answered is kept all the same.
    return result

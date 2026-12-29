"""Read an already paired comparison. No account or evaluation required; a table its member rates is kept
in the workspace of the account signed in."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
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
    relate,
    save,
    save_slots,
    snapshot,
    versions,
)
from ..comparison_answers import SOON, sync
from ..comparison_ratings import rated
from ..comparison_rubrics import asked, generate
from ..comparison_scores import answers, standing
from ..comparison_sync import fetch, remote
from ..comparison_tasks import SCOPES, link_task, task_info, task_views, validate_task
from ..comparison_titles import single_title
from ..comparison_workflow import save_workflow, workflow
from ..context import Context
from ..errors import CliError, invalid_input
from ..i18n import _
from ..output import Result
from .compare_cell import RATES, SIDES, edit


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    area = subcommands.add_parser("compare", parents=[common], help=_("compare local outputs side by side without uploading them"),
                                  description=_("Open a local three-column table. Each row needs original, before and after strings. Optional: group and context."))
    area.add_argument("file", nargs="?", help=_("Local JSON file, - for stdin, or omit to reopen saved comparisons"))
    area.add_argument("after", nargs="?", help=_("second answer file or directory"))
    area.add_argument("--benchmark", help=_("Read evidence for each task from two local run directories"))
    area.add_argument("--task", help=_("stable local task ID to save or reopen comparisons"))
    area.add_argument("--workflow", help=_("attach local preference and benchmark evidence to a saved --task"))
    area.add_argument("--rubrics", nargs="?", const="", metavar="MODEL", help=_("have SuperEval write the criteria of every question of a saved --task"))
    area.add_argument("--scores", nargs="?", const="", metavar="MODEL", help=_("have SuperEval score both columns of a saved --task on the same criteria"))
    area.add_argument("--row", type=int, metavar="N", help=_("show row N of a saved --task: both cells and every answer it has had"))
    area.add_argument("--side", choices=SIDES, help=_("the cell of --row to act on, the standard one by default"))
    area.add_argument("--rate", choices=RATES, help=_("rate the cell; none takes a rating back"))
    area.add_argument("--reason", metavar="TEXT", help=_("what is wrong with an answer rated bad"))
    area.add_argument("--use", metavar="ANSWER", help=_("put an answer of the row's history back as the standard one"))
    area.add_argument("--regenerate", action="store_true", help=_("have SuperEval write another answer in place of the bad standard one"))
    area.add_argument("--scope", choices=SCOPES, help=_("mark validation cases for the same table or keep grading audits in history"))
    area.add_argument("--title", help=_("title for two answer sets or a new local task"))
    area.add_argument("--labels", nargs=2, metavar=("LEFT", "RIGHT"), help=_("names for the two sets of replies"))
    area.add_argument("--skill", action="append", help=_("link results to a skill, or open its history without a file"))
    area.add_argument("--change", help=_("what changed in this comparison"))
    area.set_defaults(handler=compare)


def signed_in(context: Context) -> dict[str, str]:
    with contextlib.suppress(CliError):  # Comparing works without signing in too.
        return remote(context.settings, context.environ)
    return {}


async def write_rubrics(context: Context, root: Path, task: str, model: str | None, scored: bool = False) -> Result:
    """Opens the table first: it shows each question as SuperEval gets to it."""
    validate_task(task)
    questions = asked(root, task)
    plan = workflow(root, task, task_views(versions(root), task)) if questions else None
    page = read(root, plan["source"]) if plan else None
    actual = None
    if plan and questions and scored:  # The standard answers first: what they do not meet changes the criteria the others are scored on.
        questions, actual = answers(root, task, plan["source"], "before"), answers(root, task, plan["source"], "after")
    if not questions or not page:
        raise invalid_input(_("No saved comparisons for this task"))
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
        raise CliError("scores_failed" if scored else "rubrics_failed", (_("SuperEval scored no answer: {reason}") if scored else _("SuperEval wrote no criteria: {reason}")).format(reason=reason), 2)
    result.data.update({"scores" if scored else "rubrics": count}, **({"reason": reason} if count["stalled"] else {}))
    result.brief = str(count["done"])
    return result


async def compare(context: Context, args: argparse.Namespace) -> Result:
    root = directory(context.home)
    if args.row is not None:
        if not args.task or args.rubrics is not None or args.scores is not None or args.workflow or args.file or args.skill or args.change or args.title or args.labels or args.scope or args.benchmark:
            raise invalid_input(_("Use --row with a saved --task and no other inputs"))
        return await edit(root, args.task, signed_in(context), args.row, args.side or "standard", rating=args.rate, reason=args.reason, use=args.use, regenerate=args.regenerate)
    if args.side or args.rate or args.reason is not None or args.use is not None or args.regenerate:
        raise invalid_input(_("--side, --rate, --reason, --use and --regenerate need --row"))
    if args.workflow and (not args.task or args.file or args.skill or args.change or args.title or args.labels or args.scope):
        raise invalid_input(_("Use --workflow with a saved --task and no other inputs"))
    if args.rubrics is not None:
        if not args.task or args.workflow or args.file or args.skill or args.change or args.title or args.labels or args.scope:
            raise invalid_input(_("Use --rubrics with a saved --task and no other inputs"))
        return await write_rubrics(context, root, args.task, args.rubrics)
    if args.scores is not None:
        if not args.task or args.workflow or args.file or args.skill or args.change or args.title or args.labels or args.scope:
            raise invalid_input(_("Use --scores with a saved --task and no other inputs"))
        return await write_rubrics(context, root, args.task, args.scores, scored=True)
    if not args.after and args.benchmark:
        raise invalid_input(_("--benchmark requires two run directories"))
    if (args.scope and not (args.task and args.file)) or (args.task and args.file is None and args.skill):
        raise invalid_input(_("Use --scope with a file and --task. Reopen by task or by skill separately."))
    reached = None
    if args.task is not None:
        validate_task(args.task)
        if place := signed_in(context):
            reached = await asyncio.to_thread(fetch, root, args.task, place)
            if reached:
                with httpx.Client(timeout=SOON) as client:
                    await asyncio.to_thread(sync, root, args.task, place, client)
    saved = task_views(versions(root), args.task) if args.task is not None else []
    if not args.after and (args.labels or args.title and not (args.file and args.task)):
        raise invalid_input(_("--title and --labels require two answer sets"))
    if args.file is None and args.skill:
        if args.change or len(args.skill) != 1:
            raise invalid_input(_("Open one skill without a file or a change"))
        name = association(args.skill, None)["skills"][0]
        result = Result(data={"skill": name, "local": True}, brief=name)
        side_panel.open_comparison(context, result, "", skill=name)
        return result
    if args.file is None and args.change:
        raise invalid_input(_("A change needs a comparison and a skill"))
    plan = None
    try:
        if args.file is None:
            if args.task and not saved:
                raise invalid_input(_("No saved comparisons for this task"))
            history = saved if args.task else versions(root)
            if not args.task and history and history[0].get("task_id"):
                history = task_views(history, history[0]["task_id"])
            if args.workflow:
                data = json.loads(context.path(args.workflow).read_text(encoding="utf-8-sig"))
                save_workflow(root, args.task, data, history)
            plan = workflow(root, history[0]["task_id"], history) if history and history[0].get("task_id") else None
            page = read(root, plan["source"] if plan else history[0]["id"]) if history else None
            if not page:
                raise invalid_input(_("No saved comparisons. Open a JSON file with se compare FILE first."))
            count = len(json.loads(page)["rows"])
        else:
            if args.benchmark:
                from ..review import review_pair
                value = review_pair(context.path(args.benchmark), context.path(args.file), context.path(args.after), args.title, args.labels)
            elif args.after:
                value = pair_answers(context.path(args.file), context.path(args.after), args.title, args.labels)
            else:
                value = json.loads(context.stdin.read() if args.file == "-" else context.path(args.file).read_text(encoding="utf-8-sig"))
            if args.benchmark and "private_slots" in value:
                value["title"] = args.title or value["task_title"]
            if isinstance(value, dict):
                columns = value.get("columns")
                single_title(args.title, value.get("title"), *(columns if isinstance(columns, list) else []))
            page, count = snapshot(value)
            detail = artifacts(value)
            skills = args.skill or value.get("skills")
            change = args.change or value.get("change")
            info = association(skills, change) if skills is not None or change is not None else None
            if args.benchmark and value.get("private_slots"):
                save_slots(root, page, value["private_slots"])
            scope = args.scope or "main"
            if args.task:
                task_title = saved[0]["title"] if saved else args.title or json.loads(page)["title"]
                if not task_title.strip():
                    raise invalid_input(_("Invalid comparison task"))
            save(root, page, task=args.task, scope=scope)
            if args.task:
                link_task(root, page, args.task, task_title, scope)
            if args.benchmark and "private_slots" in value:
                from ..review_index import link_review
                slots = value["private_slots"]
                complete = len(slots) == count
                link_review(root, page, value["title"], "blind" if slots else "failed",
                            tasks=list(slots), labels=args.labels if complete else None)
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
            views = saved if args.file is None and saved else task_views(versions(root), membership["task_id"])
            view = next(v for v in views if v["id"] == identity(page))
            if view.get("case_keys"):
                result.data.update(rows=view["table_count"], snapshot_rows=count)
            if args.file is not None:
                plan = workflow(root, membership["task_id"], views)
            if plan:
                result.data["source_view"] = plan["source"]
                result.data["history_rows"] = view.get("table_count", count)
                result.data.update(rows=count, workflow_id=plan["revision"],
                                   preferences=len(plan.get("preferences", [])), questions=len(plan.get("questions", [])),
                                   results=len(plan.get("results", [])), candidates=len(plan.get("candidates", [])),
                                   acceptance=len(plan.get("acceptance", [])))
    if (task := result.data.get("task_id")) and (opinions := rated(root, task)):
        result.data["ratings"] = opinions
    if reached is False:
        result.data["workspace_reached"] = False
    # Only a table of a task is kept in the workspace: the page of any other is not given the account.
    side_panel.open_comparison(context, result, page, place=signed_in(context) if "task_id" in result.data else None)
    return result

"""Read an already paired comparison. No account or evaluation required; a table its member rates is kept
in the workspace of the account signed in."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
from pathlib import Path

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
from ..comparison_ratings import rated, ratings
from ..comparison_rubrics import generate, questions
from ..comparison_sync import fetch, remote
from ..comparison_tasks import SCOPES, link_task, task_info, task_views, validate_task
from ..comparison_titles import single_title
from ..comparison_workflow import save_workflow, workflow
from ..context import Context
from ..errors import CliError, invalid_input
from ..i18n import _
from ..output import Result


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    area = subcommands.add_parser("compare", parents=[common], help=_("compare local outputs side by side without uploading them"),
                                  description=_("Open a local three-column table. Each row needs original, before and after strings. Optional: group and context."))
    area.add_argument("file", nargs="?", help=_("Local JSON file, - for stdin, or omit to reopen saved comparisons"))
    area.add_argument("after", nargs="?", help=_("second answer file or directory"))
    area.add_argument("--benchmark", help=_("Read evidence for each task from two local run directories"))
    area.add_argument("--task", help=_("stable local task ID to save or reopen comparisons"))
    area.add_argument("--workflow", help=_("attach local preference and benchmark evidence to a saved --task"))
    area.add_argument("--rubrics", nargs="?", const="", metavar="MODEL", help=_("have SuperEval write the criteria of every question of a saved --task"))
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


async def write_rubrics(context: Context, root: Path, task: str, model: str | None) -> Result:
    """Opens the table first: it shows each question as SuperEval gets to it."""
    validate_task(task)
    saved = task_views(versions(root), task)
    plan = workflow(root, task, saved) if saved else None
    source = next((v for v in saved if plan and v["id"] == plan["source"]), None)
    page = read(root, source["id"]) if source else None
    if not plan or not source or not page or not source.get("case_keys"):
        raise invalid_input(_("No saved comparisons for this task"))
    place = signed_in(context)
    if not place:
        raise invalid_input(_("Run se login first: SuperEval writes the criteria"))
    result = Result(data={"task_id": task})
    side_panel.open_comparison(context, result, page, place=place)
    asked = questions(plan, json.loads(page)["rows"], ratings(root, source["id"]))
    count, reason = await generate(place, task, dict(zip(source["case_keys"], asked, strict=True)), model=model or None)
    if not count["done"] and not count["writing"]:
        raise CliError("rubrics_failed", _("SuperEval wrote no criteria: {reason}").format(reason=reason), 2)
    result.data.update(rubrics=count, **({"reason": reason} if count["stalled"] else {}))
    result.brief = str(count["done"])
    return result


async def compare(context: Context, args: argparse.Namespace) -> Result:
    root = directory(context.home)
    if args.workflow and (not args.task or args.file or args.skill or args.change or args.title or args.labels or args.scope):
        raise invalid_input(_("Use --workflow with a saved --task and no other inputs"))
    if args.rubrics is not None:
        if not args.task or args.workflow or args.file or args.skill or args.change or args.title or args.labels or args.scope:
            raise invalid_input(_("Use --rubrics with a saved --task and no other inputs"))
        return await write_rubrics(context, root, args.task, args.rubrics)
    if not args.after and args.benchmark:
        raise invalid_input(_("--benchmark requires two run directories"))
    if (args.scope and not (args.task and args.file)) or (args.task and args.file is None and args.skill):
        raise invalid_input(_("Use --scope with a file and --task. Reopen by task or by skill separately."))
    reached = None
    if args.task is not None:
        validate_task(args.task)
        if place := signed_in(context):
            reached = await asyncio.to_thread(fetch, root, args.task, place)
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

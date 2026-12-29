"""One cell of a task's table from the command line: everything a person can do to it on the page."""

from __future__ import annotations

import asyncio
from pathlib import Path

import httpx

from ..comparison_answers import Answers, mark, replace, send_tables, sync
from ..comparison_ratings import told
from ..comparison_sync import fetch
from ..comparison_tasks import validate_task
from ..errors import CliError, invalid_input
from ..i18n import _
from ..output import Result

SIDES = ("standard", "actual")
RATES = ("good", "fair", "bad", "none")


def cell(answers: Answers, row: int) -> dict:
    """The question of this row, what stands in each column, and every answer it has had, newest first."""
    key = answers.keys[row - 1]
    shown, source = answers.shown()[key], (answers.plan or {})["source"]
    history = [{k: one[k] for k in ("id", "text", "description", "tags", "rating", "reason") if k in one} for one in shown["history"]]
    actual = next((one["id"] for one in shown["history"] if {"id": source, "row": row, "side": "after"} in one["cells"]), None)
    names = (answers.plan or {}).get("tasks")
    return {"row": row, "task": names[row - 1] if names else answers.originals[key], "original": answers.originals[key], "standard": shown["current"], "actual": actual,
            **({"state": shown["state"]} if "state" in shown else {}), "if_bad": shown["if_bad"], "history": history}


def _lines(found: dict) -> list[str]:
    names = {"good": _("good"), "fair": _("fair"), "bad": _("bad")}
    lines = [found["task"]]
    for one in found["history"]:
        columns = [name for name, side in ((_("standard"), "standard"), (_("actual"), "actual")) if one["id"] == found[side]]
        notes = [*columns, *([names[one["rating"]]] if one.get("rating") else []), *([one["reason"]] if one.get("reason") else [])]
        lines.append(f"{one['id'][:8]}  {one['text']}" + (f"  ({', '.join(notes)})" if notes else ""))
    return lines


async def edit(root: Path, task: str, place: dict[str, str], row: int, side: str, *, rating: str | None, reason: str | None,
               use: str | None, regenerate: bool) -> Result:
    validate_task(task)
    if (rating is not None and use is not None) or (use is not None and (regenerate or side == "actual")) or (regenerate and (side == "actual" or rating not in (None, "bad"))):
        raise invalid_input(_("Do one thing to a cell at a time. --use and --regenerate are for the standard column."))
    if reason is not None and (not told(reason) or not (rating == "bad" or regenerate)):
        raise invalid_input(_("A --reason of at most 500 characters goes with --rate bad or --regenerate"))
    reached = None
    with httpx.Client() as client:
        if place:
            reached = await asyncio.to_thread(fetch, root, task, place) and await asyncio.to_thread(sync, root, task, place, client)
        answers = Answers(root, task)
        if not answers.plan:
            raise invalid_input(_("This task has no table with a standard column. Save one with se compare --task ID --workflow FILE."))
        if not 1 <= row <= len(answers.keys):
            raise invalid_input(_("Rows of this table are 1 to {count}").format(count=len(answers.keys)))
        key, found = answers.keys[row - 1], cell(answers, row)
        target = found[side]
        if use is not None:
            fits = [one["id"] for one in found["history"] if one["id"].startswith(use)]
            if len(use) < 6 or len(fits) != 1:
                raise invalid_input(_("--use takes the id of one answer in this row's history, or its first 6 characters or more"))
            target = fits[0]
        acts = rating is not None or use is not None or regenerate
        if acts and not target:
            raise invalid_input(_("This cell has no answer"))
        stands = target == found["standard"]
        if rating == "bad" and stands and found["if_bad"] == "rewrite" and not regenerate:
            raise invalid_input(_("Rating this answer bad has SuperEval write another one, charged to your account. Add --regenerate to go ahead."))
        if regenerate and not place:
            raise invalid_input(_("Run se login first: SuperEval writes the answer"))
        if regenerate and rating is None and "state" not in found:
            raise invalid_input(_("The standard answer of this row is not rated bad. Use --rate bad --regenerate."))
        if acts:
            value = "bad" if regenerate else None if rating == "none" else rating
            kept = next(one.get("reason") for one in found["history"] if one["id"] == target)
            mark(root, task, key, target, place, value=value, reason=reason if reason is not None else kept if value == "bad" else None, choose=use is not None)
            if place:
                reached = await asyncio.to_thread(sync, root, task, place, client)
                await asyncio.to_thread(send_tables, root, task, key, str(target), place, client)
        if regenerate:
            done, code = await asyncio.to_thread(replace, root, task, key, place, client)
            if not done:
                raise CliError(code or "answer_failed", _("The rating is kept, but no answer was written. Try again with --regenerate."), 2)
        found = cell(Answers(root, task), row)
    result = Result(data={"task_id": task, **found, **({"workspace_reached": False} if reached is False else {})}, brief=str(found["standard"] or ""))
    result.lines = _lines(found)
    return result

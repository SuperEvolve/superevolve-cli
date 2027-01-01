"""One cell of a task's table from the command line: everything a person can do to it on the page."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx

from ..comparison import read, versions
from ..comparison_answers import Answers, mark, replace, sync
from ..comparison_criteria import rows_of
from ..comparison_outputs import with_outputs
from ..comparison_ratings import told
from ..comparison_store import AT_ONCE, bring_together, send_opinions
from ..comparison_tasks import task_views, validate_task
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
    names, kinds = (answers.plan or {}).get("tasks"), (answers.plan or {}).get("answers")
    return {"row": row, "task": names[row - 1] if names else answers.originals[key], "original": answers.originals[key], "kind": kinds[row - 1] if kinds else "standard", "standard": shown["current"], "actual": actual,
            **({"state": shown["state"]} if "state" in shown else {}), "if_bad": shown["if_bad"], "history": history}


def filled(root: Path, task: str, row: int) -> dict:
    """A row as it is shown, of a table nobody rates the standard answers of: to see that all that was put in is there."""
    views = task_views(versions(root), task)
    page = read(root, views[0]["id"]) if views else None
    if not page:
        raise invalid_input(_("No saved comparisons for this task"))
    data = json.loads(page)
    rows = with_outputs(root, views[0]["id"], data)
    if not 1 <= row <= len(rows):
        raise invalid_input(_("Rows of this table are 1 to {count}").format(count=len(rows)))
    return {"row": row, "view_id": views[0]["id"], "columns": data["columns"], **({"case": data["case_ids"][row - 1]} if data.get("case_ids") else {}), **rows[row - 1]}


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
            reached = await asyncio.to_thread(bring_together, root, task, place, most=AT_ONCE) is not False and await asyncio.to_thread(sync, root, task, place, client)
        answers = Answers(root, task)
        if not answers.plan and side == "standard" and rating is None and use is None and not regenerate:
            shown = filled(root, task, row)
            result = Result(data={"task_id": task, **shown}, brief=shown["original"])
            result.lines = [shown["original"], *(f"{at}. {one}" for at, one in enumerate(shown.get("criteria", []), 1))]
            return result
        if not answers.plan:
            raise invalid_input(_("This task has no table with a standard column. Save one with se eval table FILE --task ID."))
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
            mark(root, task, key, target, value=value, reason=reason if reason is not None else kept if value == "bad" else None, choose=use is not None)
            if place:
                reached = await asyncio.to_thread(send_opinions, root, task, place, client)
        if regenerate:
            done, code = await asyncio.to_thread(replace, root, task, key, place, client)
            if not done:
                raise CliError(code or "answer_failed", _("The rating is kept, but no answer was written. Try again with --regenerate."), 2)
        found = cell(Answers(root, task), row)
    result = Result(data={"task_id": task, **found, **({"workspace_reached": False} if reached is False else {})}, brief=str(found["standard"] or ""))
    result.lines = _lines(found)
    return result


async def put_back(root: Path, task: str, place: dict[str, str], rows: str) -> Result:
    """The last answer the person rated good stands again as the standard one, in every row asked for."""
    validate_task(task)
    reached = None
    with httpx.Client() as client:
        if place:
            reached = await asyncio.to_thread(bring_together, root, task, place, most=AT_ONCE) is not False and await asyncio.to_thread(sync, root, task, place, client)
        answers = Answers(root, task)
        if not answers.plan:
            raise invalid_input(_("This task has no table with a standard column. Save one with se eval table FILE --task ID."))
        shown, without = [], []
        for row in rows_of(rows, len(answers.keys)):
            key = answers.keys[row - 1]
            good = sorted((one["rated_at"], at) for at, one in answers.found[key].items() if one["rating"] == "good")
            if good and mark(root, task, key, good[-1][1], choose=True):
                shown.append(row)
            else:
                without.append(row)
        if shown and place:
            reached = await asyncio.to_thread(send_opinions, root, task, place, client)
    if not shown:
        raise invalid_input(_("No answer of these rows was ever rated good, so there is none to put back"))
    answers = Answers(root, task)
    cells = [cell(answers, row) for row in shown]
    result = Result(data={"task_id": task, "rows": [{k: one[k] for k in ("row", "task", "standard")} | {"text": next(had["text"] for had in one["history"] if had["id"] == one["standard"])} for one in cells],
                          **({"without": without} if without else {}), **({"workspace_reached": False} if reached is False else {})}, brief=str(len(shown)))
    result.lines = [_("Put back in {count} rows").format(count=len(shown)), *([_("Never rated good, left as they are: {rows}").format(rows=", ".join(map(str, without)))] if without else [])]
    return result

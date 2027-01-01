"""The criteria of some rows from the command line: print them, or change one and score again what that touches."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx

from .. import side_panel
from ..comparison import read, versions
from ..comparison_criteria import change, every_answer, found, rows_of
from ..comparison_rubrics import asked, generate, rubrics
from ..comparison_scores import _listed
from ..comparison_store import AT_ONCE, bring_together
from ..comparison_tasks import task_views, validate_task
from ..comparison_workflow import workflow
from ..context import Context
from ..errors import CliError, invalid_input
from ..i18n import _
from ..output import Result


async def edit_criteria(context: Context, root: Path, task: str, place: dict[str, str], rows: str, *, add: str | None, was: str | None, to: str | None, model: str | None) -> Result:
    validate_task(task)
    if not place:
        raise invalid_input(_("Run se login first: SuperEval keeps the criteria"))
    await asyncio.to_thread(bring_together, root, task, place, most=AT_ONCE)
    questions = asked(root, task)
    plan = workflow(root, task, task_views(versions(root), task)) if questions else None
    page = read(root, plan["source"]) if plan else None
    if not questions or not plan or not page:
        raise invalid_input(_("No saved comparisons for this task"))
    keys, text = list(questions), (add if add is not None else to)
    picked = rows_of(rows, len(keys))
    if text is not None:
        text = text.strip()
        if not 1 <= len(text) <= 2000:
            raise invalid_input(_("A criterion is 1 to 2000 characters"))
    with httpx.Client(timeout=30) as client:
        try:
            held = {key: [one["text"] for one in kept["criteria"]] for key, kept in rubrics(place, task, client).items() if kept["state"] == "done"}
            before = {(one["question_id"], one["answer_id"]): one for one in _listed(place, task, client) if one["state"] == "done"}
        except (httpx.HTTPError, ValueError, KeyError) as error:
            raise CliError("unavailable", _("SuperEval's criteria could not be read. Run this again."), 2) from error
        lacking = [row for row in picked if keys[row - 1] not in held]
        if lacking:
            raise invalid_input(_("No criteria yet in rows {rows}. Run se benchmark criteria {task} first").format(rows=", ".join(map(str, lacking)), task=task))
        names = plan.get("tasks") or [one["question"] for one in questions.values()]
        if add is None and was is None:
            return _shown(task, [{"row": row, "task": names[row - 1], "criteria": held[keys[row - 1]]} for row in picked])
        # Every row is looked up before any is changed.
        meant = {row: found(held[keys[row - 1]], was) if was is not None else None for row in picked}
        if was is not None and (unknown := [row for row, one in meant.items() if one is None]):
            raise invalid_input(_("Rows {rows} have no single criterion by that number or those words. Print them with --row").format(rows=", ".join(map(str, unknown))))
        result = Result(data={"task_id": task})
        side_panel.open_comparison(context, result, page, place=place)
        for row in picked:
            held[keys[row - 1]] = await asyncio.to_thread(change, place, task, keys[row - 1], client, was=meant[row], text=text)
        touched = {keys[row - 1] for row in picked}
        standard, actual = ({path: body for path, body in some.items() if path.split("/")[0] in touched and (path.split("/")[0], path.split("/")[-1]) in before} for some in every_answer(root, task, plan["source"]))
        count, reason = {"done": 0, "writing": 0, "stalled": 0}, None
        for some in (standard, {path: body for path, body in actual.items() if path.split("/")[-1] not in {one.split("/")[-1] for one in standard}}):
            if some:
                more, late, _code = await generate(place, task, some, model=model)
                count, reason = {k: count[k] + more[k] for k in count}, late or reason
        after = {(one["question_id"], one["answer_id"]): one for one in _listed(place, task, client) if one["state"] == "done"} if standard or actual else {}
    stands = {path.split("/")[-1] for path in standard}
    told = []
    for row in picked:
        key = keys[row - 1]
        scores = [{"answer": at[1], "side": "standard" if at[1] in stands else "actual", "before": one["score"], "after": after[at]["score"],
                   **({"on_it": next((s["score"] for s in after[at]["scores"] if s["criterion"] == text), None), "reason": next((s["reason"] for s in after[at]["scores"] if s["criterion"] == text), None)} if text else {})}
                  for at, one in before.items() if at[0] == key and at in after]
        told.append({"row": row, "task": names[row - 1], "criteria": held[key], "scores": scores})
    result.data.update(rows=told, scores=count, **({"reason": reason} if count["stalled"] else {}))
    result.brief = str(len(picked))
    result.lines = [line for one in told for line in (f"{one['row']}. {one['task']}", *(f"   {'* ' if s['side'] == 'standard' else ''}{s['before']} -> {s['after']}" + (f"  {s['reason']}" if s.get("reason") else "") for s in one["scores"]))]
    if count["stalled"]:
        result.lines.append(_("The criteria are changed, but {count} answers were not scored: {reason}. Run se eval score {task}").format(count=count["stalled"], reason=reason, task=task))
    return result


def _shown(task: str, rows: list[dict]) -> Result:
    result = Result(data={"task_id": task, "rows": rows}, brief=json.dumps(len(rows)))
    result.lines = [line for one in rows for line in (f"{one['row']}. {one['task']}", *(f"   {at}. {text}" for at, text in enumerate(one["criteria"], 1)))]
    return result

"""The criteria of some rows from the command line: print them, or change one and score again what that touches."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx

from .. import side_panel
from ..comparison import read, versions
from ..comparison_answers import Answers
from ..comparison_contents import shown
from ..comparison_criteria import change, every_answer, found, rows_of
from ..comparison_rubrics import asked, generate, rubrics, saved_benchmark
from ..comparison_scores import _listed
from ..comparison_store import AT_ONCE, bring_together
from ..comparison_tasks import task_views, validate_task
from ..comparison_workflow import workflow
from ..context import Context
from ..errors import CliError, invalid_input
from ..i18n import _
from ..output import Result


async def edit_criteria(context: Context, root: Path, task: str, place: dict[str, str], rows: str | None, *, add: str | None, was: str | None, to: str | None, model: str | None) -> Result:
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
    picked = rows_of(rows or "all", len(keys))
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
        if rows is None and was is not None:  # Every row that has it, whatever the others say.
            picked = [row for row in picked if found(held.get(keys[row - 1], []), was)]
            if not picked:
                raise invalid_input(_("No row has a single criterion by those words. Print them with --row all"))
        lacking = [row for row in picked if keys[row - 1] not in held]
        if lacking:
            raise invalid_input(_("No criteria yet in rows {rows}. Run se table criteria {task} first").format(rows=", ".join(map(str, lacking)), task=task))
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
        cells = shown(Answers(root, task))
        # A table never scored stays so. In one that is, whatever it shows gets its score, and what was scored before keeps one.
        due = {at for at in {*before, *(cells if before else ())} if at[0] in touched}
        standard, actual = ({path: body for path, body in some.items() if (path.split("/")[0], path.split("/")[-1]) in due} for some in every_answer(root, task, plan["source"]))
        count, reason = {"done": 0, "writing": 0, "stalled": 0}, None
        for some in (standard, {path: body for path, body in actual.items() if path.split("/")[-1] not in {one.split("/")[-1] for one in standard}}):
            if some:
                more, late, _code = await generate(place, task, some, model=model)
                count, reason = {k: count[k] + more[k] for k in count}, late or reason
        after = {(one["question_id"], one["answer_id"]): one for one in _listed(place, task, client) if one["state"] == "done"} if standard or actual else {}
        try:
            saved = saved_benchmark(place, task, client)
        except (httpx.HTTPError, ValueError):
            saved = None  # The change is made either way.
    told = []
    for row in picked:
        key = keys[row - 1]
        scores = [{"answer": at[1], "column": cells.get(at, "earlier"), "side": "standard" if cells.get(at) == "standard" else "actual", **({"before": before[at]["score"]} if at in before else {}), "after": one["score"],
                   **next(({"on_it": s["score"], "reason": s["reason"]} for s in one["scores"] if s["criterion"] == text), {})}
                  for at, one in after.items() if at[0] == key and at in due]
        told.append({"row": row, "task": names[row - 1], "criteria": held[key], "scores": sorted(scores, key=lambda one: one["column"] != "standard")})
    result.data.update(rows=told, scores=count, **({"reason": reason} if count["stalled"] else {}))
    if saved:
        result.data["benchmark"] = saved
    result.brief = str(len(picked))
    result.lines = [line for one in told for line in (f"{one['row']}. {one['task']}", *(f"   {s['column']}: {s.get('before', '-')} -> {s['after']}" + (f"  {s['reason']}" if s.get("reason") else "") for s in one["scores"]))]
    if saved and saved["state"] == "current":
        result.lines.append(_("The benchmark {name} has it, as version {version}").format(name=saved["name"], version=saved.get("version", "")))
    elif saved:
        result.lines.append(_("The benchmark {name} does not have it yet: SuperEval brings it in by itself, before the next run at the latest").format(name=saved["name"]))
    if count["stalled"]:
        result.lines.append(_("The criteria are changed, but {count} answers were not scored: {reason}. Run se table score {task}").format(count=count["stalled"], reason=reason, task=task))
    return result


def _shown(task: str, rows: list[dict]) -> Result:
    result = Result(data={"task_id": task, "rows": rows}, brief=json.dumps(len(rows)))
    result.lines = [line for one in rows for line in (f"{one['row']}. {one['task']}", *(f"   {at}. {text}" for at, text in enumerate(one["criteria"], 1)))]
    return result

"""The expected answer of a question that came with none: the one the person called good, of all its runs the latest rated.

Nothing is kept for it. It follows from the ratings, so rating another one good replaces it, and taking the rating back takes it away."""
from __future__ import annotations

import json
from pathlib import Path

from .comparison_outputs import STANDARD, with_outputs
from .comparison_ratings import entries, timed
from .comparison_tasks import task_info, task_views


def expected(root: Path, view: str) -> dict[int, dict]:
    """By row: {"id", "row", "side"} of the cell that answers it. A table with a column of standard answers has its own way."""
    from .comparison import versions
    from .comparison_workflow import workflow
    task = task_info(root, view).get("task_id")
    if not task or not any(one["value"] == "good" for one in entries(root, task).values()):
        return {}
    views = task_views(versions(root), task)
    plan = workflow(root, task, views)
    if plan and "answer" in (plan.get("roles") or []):
        return {}
    found: dict[str, tuple[str, dict]] = {}
    for one in sorted(views, key=lambda one: one["id"] != view):  # The same answer may be in several tables: the one that is open goes first.
        for cell, kept in timed(root, one["id"]).items() if one.get("case_keys") else ():
            number, side = cell.split(".")
            case = one["case_keys"][int(number) - 1]
            if kept["value"] == "good" and kept["rated_at"] > found.get(case, ("",))[0]:
                found[case] = kept["rated_at"], {"id": one["id"], "row": int(number), "side": side}
    keys = next((one["case_keys"] for one in views if one["id"] == view and one.get("case_keys")), [])
    return {number: found[case][1] for number, case in enumerate(keys, 1) if case in found}


def with_expected(root: Path, view: str, page: str) -> str:
    """The page's rows, each without a standard answer showing the one chosen for it."""
    from .comparison import read
    data = json.loads(page)
    chosen: dict[int, dict] = expected(root, view)
    pages: dict[str, list[dict]] = {}
    if not chosen:
        return page
    for number, row in enumerate(data["rows"], 1):
        at = chosen.get(number)
        if not at or STANDARD + "_output" in row:
            continue
        if at["id"] not in pages:
            pages[at["id"]] = with_outputs(root, at["id"], json.loads(read(root, at["id"]) or "{}"))
        own, side = pages[at["id"]][at["row"] - 1], at["side"]
        left = own.get(side + "_output", {})
        row.update({"kind": "expected", STANDARD + "_cell": at, STANDARD + "_output": {"reply": left.get("reply") or own[side], "files": left.get("files", [])},
                    **({STANDARD + "_meta": own[side + "_meta"]} if own.get(side + "_meta") else {})})
    return json.dumps(data, ensure_ascii=False)

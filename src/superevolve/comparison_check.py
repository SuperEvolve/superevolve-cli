"""What every table of an evaluation has to have, whoever fills it: the whole question, a head that says what produced
each column, and nothing that contradicts itself. A table without them is saved but not handed over. A standard answer,
criteria and scores are told when they are missing, for not every benchmark has them."""

from __future__ import annotations

import json
import re
from pathlib import Path

from .comparison_expected import expected
from .comparison_outputs import (
    CRITERIA,
    MAKE,
    OPTIONAL,
    REQUIRED,
    SIDES,
    STANDARD,
    _asked,
    _case,
    _questions,
    _reasons,
    _runs,
    not_run,
    outputs,
)
from .comparison_record import record
from .comparison_tasks import task_info
from .comparison_workflow import workflow
from .errors import invalid_input
from .i18n import _

NAMED = 10  # As many as are named; the counts are of all of them.
SLACK = 1.0  # Points a total may be off by rounding.
CODE = re.compile(r"\btest\.sh\b|\btest_\w+(?:\.py|\b)|\A\s*(?:#!|assert\b|def\b|import\b|from \w+ import\b)")
CAP = re.compile(r"^\s*(?:\u5c01\u9876|cap\b)", re.IGNORECASE)
MARKS = re.compile(r"[\uff08(]\s*(\d+(?:\.\d+)?)\s*(?:\u5206|points?|pts|marks?)\s*[\uff09)]", re.IGNORECASE)


def worded(criteria: list[str]) -> bool:
    """Whether they say what is checked. The name of a test does not."""
    return bool(criteria) and not any(re.fullmatch(r"[\w:.\[\]-]*[_:.\[][\w:.\[\]-]*", one) for one in criteria)


def _total(criteria: list[str], given: list[float | None], score: float) -> str | None:
    """Why a total cannot come from the scores of its items. A cap that is among them accounts for a lower one."""
    items, given = given, [one for one in given if one is not None]
    if not given or len(given) < len(items) and score < 100:
        return None  # What is not known may be what the total comes from.
    capped = any(CAP.search(one) and got is not None and got < 100 for one, got in zip(criteria, items, strict=True))
    if score > max(given) + SLACK or score < min(given) - SLACK and not capped:
        return _("the total {score:g} is outside its items, {low:g} to {high:g}").format(score=score, low=min(given), high=max(given))
    if score >= 100 and min(given) < 100:
        return _("the total is full, but item {item} is not").format(item=items.index(min(given)) + 1)
    marks = [float(found[1]) if (found := MARKS.search(one)) else 0.0 for one in criteria]
    if len(given) == len(items) and abs(sum(marks) - 100) < 0.01 and abs(right := sum(mark * one for mark, one in zip(marks, given, strict=True)) / 100 - score) > SLACK and not (capped and right > 0):
        return _("the total is {score:g}, but its items add up to {sum:g}").format(score=score, sum=round(right + score, 1))
    return None


def look(root: Path, view: str) -> tuple[dict[str, list[str]], list[dict]]:
    """By task, what is missing; and what somebody should look at again, naming the task, the side and the item."""
    from .comparison import read
    data = json.loads(read(root, view) or '{"rows": []}')
    cells, listed = outputs(root, view, data), _questions(root, view, CRITERIA)
    chosen = expected(root, view)
    lacks: dict[str, list[str]] = {}
    odd: list[dict] = []
    for number in range(1, len(data["rows"]) + 1):
        case, missing = _case(data, number), []
        criteria = listed.get(case, [])
        if f"{number}.{STANDARD}" not in cells and number not in chosen:
            missing.append("standard")
        if not worded(criteria):
            missing.append("criteria")
        for at, one in enumerate(criteria, 1):
            if worded([one]) and CODE.search(one):
                odd.append({"case": case, "item": at, "problem": _("the criterion is written in code, or names a file of the judge")})
        for side in SIDES:
            one = cells.get(f"{number}.{side}", {})
            if one and not_run(one) or one.get("score") is None and not one.get("scores"):
                continue
            given = [item["score"] for item in one.get("scores", [])]
            if not given or len(given) != len(criteria):
                missing.append(f"scores.{side}")
            elif one.get("score") is not None and (why := _total(criteria, given, one["score"])):
                odd.append({"case": case, "side": side, "problem": why})
        if missing:
            lacks[case] = missing
    return lacks, odd


def to_check(root: Path, view: str) -> dict:
    odd = look(root, view)[1]
    return {"to_check": {"count": len(odd), "first": odd[:NAMED]}}  # None is said too: nothing told is no answer.


def bound(root: Path, view: str, data: dict) -> bool:
    """Whether the table is of an evaluation. One whose standard answers somebody rates by hand has a plan and no outputs."""
    told = task_info(root, view)
    if not (data.get("case_ids") and data.get("runs") and told.get("task_id")) or told.get("scope") != "main":
        return False
    return bool(outputs(root, view, data) or _questions(root, view, CRITERIA)) or not record(root, told["task_id"]).get("plans")


def settle(root: Path, view: str) -> dict:
    """Whether the table may be handed over, what is to be put right first, and what was explained instead."""
    from .comparison import read
    data = json.loads(read(root, view) or '{"rows": []}')
    if not bound(root, view, data):
        return {}
    why, asked, cells = _reasons(root, view), _asked(root, view), outputs(root, view, data)
    lacks, odd, plan = *look(root, view), _planned(root, view)
    found: dict[str, list[str]] = {what: [] for what in (*REQUIRED, *OPTIONAL)}
    for number, row in enumerate(data["rows"], 1):
        case = _case(data, number)
        if not asked.get(case, {}).get("task") and not plan.get("originals") and not re.search(r"\s|[^\x00-\x7f]", row["original"].strip()):
            found["task"].append(case)  # One word is the name of a question, not the question.
        for one in lacks.get(case, []):
            what, _dot, side = one.partition(".")
            found[what].append(f"{case}.{side}" if side else case)
        for side in SIDES:
            one = cells.get(f"{number}.{side}", {})
            if one.get("score") is None and not one.get("scores") and not (one and not_run(one)):
                found["score"].append(f"{case}.{side}")
            # Points above none were given for something. What the platform ran it tells itself, and there is no more to be had.
            if (one.get("score") or 0) > 0 and one.get("files") == [] and not one.get("reply") and not data["runs"][SIDES.index(side)]["id"].startswith("evr_"):
                found["answer"].append(f"{case}.{side}")
    found["check"] = list(dict.fromkeys(one["case"] for one in odd))
    named = _runs(root, view)
    planned = {one["side"]: one["make"] for one in plan.get("results", []) if one.get("view") == view and "make" in one}  # The page shows these first.
    for at, (run, side) in enumerate(zip(data["runs"], SIDES, strict=True)):
        waiting = all(not_run(cells.get(f"{number}.{side}", {"files": [0]})) for number in range(1, len(data["rows"]) + 1))
        made = planned.get(at) or named.get(run["id"], {}).get("make", {})
        # An answer written with its question was made by nobody's agent.
        if not waiting and not run["id"].startswith("draft-") and not all(made.get(key) for key in MAKE):
            found["make"].append(run["id"])
    said = [case for case in found["check"] if "check" in {**why.get("*", {}), **why.get(case, {})}]
    found["check"] = [case for case in found["check"] if case not in said]
    left, empty = ({what: {"count": len(found[what]), "first": found[what][:NAMED]} for what in kind if found[what]} for kind in (REQUIRED, OPTIONAL))
    return {"ready": not left, **({"must_fix": left} if left else {}), **({"optional": empty} if empty else {}), **({"explained": len(said)} if said else {})}


def told_runs(root: Path, saved: list[dict], value: dict) -> list[dict]:
    """What produced each column of a table about to be saved, taken out of it. One that does not say is refused before
    anything is saved: its head could not name the component pack, the model and the agent."""
    runs, told, lacking = value.get("runs"), [], []
    if not isinstance(runs, list) or any(not isinstance(one, dict) or not isinstance(one.get("id"), str) for one in runs):
        return []  # Said by what reads the table.
    known = {one["id"]: view["id"] for view in saved for one in view.get("runs") or []}
    columns = value.get("columns") if isinstance(value.get("columns"), list) else []
    for at, run in enumerate(runs):
        make, about = run.pop("make", None), run.pop("about", None)
        made = make if isinstance(make, dict) else {}
        before = _runs(root, known[run["id"]]).get(run["id"], {}).get("make", {}) if run["id"] in known else {}
        if missing := [key for key in MAKE if not made.get(key) and not before.get(key)]:
            lacking.append(f"{run['id']}: {', '.join(missing)}")
        elif made:
            full = {**before, **made}
            name = columns[at + 1] if len(columns) > at + 1 and isinstance(columns[at + 1], str) and columns[at + 1].strip() else str(full["model"])
            told.append({"id": run["id"], "name": name, "about": about or _(", ").join(str(full[key]) for key in ("harness", "model", "prompt")), "make": full})
    if lacking:
        raise invalid_input(_("Nothing was saved. Each of the runs has to say what produced it, as \"make\": {{\"prompt\": component pack, \"model\": model, \"harness\": agent}}. Missing: {missing}").format(missing="; ".join(lacking)))
    return told


def _planned(root: Path, view: str) -> dict:
    """The plan of the table's task, which may hold the questions in full and what produced a column."""
    from .comparison import versions
    from .comparison_tasks import task_views
    task = task_info(root, view)["task_id"]
    return workflow(root, task, task_views(versions(root), task)) or {}


__all__ = ["bound", "look", "settle", "to_check", "told_runs", "worded"]

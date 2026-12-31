"""An agent's own answers as a column of a saved table: it reads the questions alone, and hands in nothing but its answers.

The standard answers are never in what it reads, so none of its answers can come from them. The left column is taken
from the saved table here."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .comparison import read, snapshot
from .comparison_outputs import _case, _questions
from .comparison_workflow import MAKE, save_workflow, workflow
from .errors import invalid_input
from .i18n import _

RUN_ID = re.compile(r"[A-Za-z0-9][\w./:@-]{0,199}")
FIELDS = {"case", "reply", "description", "tags", "files"}


def _base(root: Path, task: str, saved: list[dict]) -> tuple[str, dict, dict]:
    """The table the task opens with: its id, its page, and its plan when it has one."""
    if not saved:
        raise invalid_input(_("No saved comparisons for this task"))
    plan = workflow(root, task, saved) or {}
    view = plan.get("source") or saved[0]["id"]
    page = read(root, view)
    if not page:
        raise invalid_input(_("No saved comparisons for this task"))
    return view, json.loads(page), plan


def asked(root: Path, task: str, saved: list[dict]) -> list[dict[str, str]]:
    """Each question by its id, as it is put to an agent. No answer, criterion or score is in it."""
    view, data, plan = _base(root, task, saved)
    whole, sent = _questions(root, view, "task"), plan.get("originals")
    return [{"case": (case := _case(data, number)), "task": "\n\n".join(sent[number - 1]) if sent else whole.get(case) or row["original"]}
            for number, row in enumerate(data["rows"], 1)]


def described(root: Path, task: str, saved: list[dict]) -> bool:
    """Whether the expected answers of this table are a name and what is said of it."""
    return any("description" in (row.get("before_meta") or {}) for row in _base(root, task, saved)[1]["rows"])


def is_answers(value: object) -> bool:
    return isinstance(value, dict) and "answers" in value and "rows" not in value


def _said(one: Any, cases: list[str]) -> dict[str, Any]:
    if (not isinstance(one, dict) or set(one) - FIELDS or one.get("case") not in cases or not isinstance(one.get("reply", ""), str)
            or not (one.get("reply", "").strip() or one.get("files"))):
        raise invalid_input(_("Each answer needs the case of a question of this table, and a reply, files or both: {given}").format(given=json.dumps(one, ensure_ascii=False)[:120]))
    if ("description" in one or "tags" in one) and not one.get("reply", "").strip():
        raise invalid_input(_("A description goes with a reply"))
    return one


def answered(root: Path, task: str, saved: list[dict], value: dict) -> tuple[str, int, dict]:
    """The page with these answers on the right of what the table has on the left, its rows, and what to attach to it."""
    _view, data, _plan = _base(root, task, saved)
    run, given = value.get("run"), value["answers"]
    if (set(value) - {"run", "answers"} or not isinstance(run, dict) or set(run) - {"version"} != {"id", *MAKE} or any(not isinstance(one, str) or not one.strip() for one in run.values())
            or not RUN_ID.fullmatch(run["id"])):
        raise invalid_input(_("Answers need a run with its id, prompt (what was added to the agent), model and harness (the agent)"))
    if not data.get("runs"):
        raise invalid_input(_("This table does not say which runs it shows, so a column cannot be added to it"))
    cases = [_case(data, number) for number in range(1, len(data["rows"]) + 1)]
    if not isinstance(given, list) or not given:
        raise invalid_input(_("Expected answers to be a non-empty list"))
    said = {one["case"]: one for one in (_said(one, cases) for one in given)}
    if len(said) != len(given):
        raise invalid_input(_("A question is answered twice"))
    rows = []
    for case, row in zip(cases, data["rows"], strict=True):
        one = said.get(case, {})
        rows.append({**{key: row[key] for key in ("original", "before", "group", "context", "before_meta") if row.get(key) is not None}, "after": one.get("reply", "").strip(),
                     **({"after_meta": {"description": one["description"], "tags": one.get("tags", [])}} if "description" in one else {})})
    page, count = snapshot({**{key: data[key] for key in ("title", "case_ids", "guidance") if key in data}, "columns": [*data["columns"][:2], run["model"].strip()],
                            "runs": [data["runs"][0], {"id": run["id"]}], "rows": rows})
    make = {key: run[key].strip() for key in MAKE}
    told = [" ".join(filter(None, (make["harness"], run.get("version", "")))), make["model"], make["prompt"]]
    return page, count, {"runs": [{"id": run["id"], "name": make["model"], "about": ", ".join(told), "make": make}],
                         "rows": [{"case": one["case"], "after": {"files": one["files"]}} for one in given if one.get("files")]}


def newest(root: Path, task: str, views: list[dict], view: str) -> None:
    """The table opens with the answers just added. What it expects stays on the left: every such page has it from the one before."""
    plan = workflow(root, task, views)
    if plan and plan.get("roles") == ["answer", "current"] and plan["source"] != view:
        save_workflow(root, task, {**{key: value for key, value in plan.items() if key not in ("revision", "revisions")}, "source": view}, views)

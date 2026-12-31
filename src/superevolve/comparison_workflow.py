"""Append-only task evidence. This index cannot start runs, vote or deploy anything."""
from __future__ import annotations

import json
import time
from pathlib import Path

from .comparison_record import change, record
from .comparison_tasks import validate_task
from .comparison_titles import single_title
from .errors import CliError, invalid_input
from .i18n import _

ROLES = ("answer", "current")
KINDS = ("standard", "expected")
MAKE = ("prompt", "model", "harness")


def _require(value, field: str) -> None:
    if not value:
        raise invalid_input(_("Invalid task evidence or missing reference in {field}").format(field=field))


def _texts(item, *fields):
    for name in fields:
        _require(isinstance(item.get(name), str) and item[name].strip(), name)


def _items(data, field):
    items = data.get(field, [])
    _require(isinstance(items, list), field)
    result = {}
    for item in items:
        _require(isinstance(item, dict), field)
        _texts(item, "id", "title")
        _require(item["id"] not in result, field)
        result[item["id"]] = item
    return result


def _refs(item, field, available):
    values = item.get(field)
    _require(isinstance(values, list) and values and all(isinstance(i, str) and i in available for i in values)
             and len(set(values)) == len(values), field)


def validate(data: dict, views: list[dict]) -> None:
    _require(isinstance(data, dict) and data.keys() <= {
        "source", "choice", "preferences", "benchmark", "questions", "results", "candidates", "acceptance", "columns", "roles", "tasks", "types", "answers", "tags", "originals", "goal",
    }, "workflow")
    _texts(data, "source")
    if "goal" in data:  # What this table is trying to improve, in one sentence.
        _texts(data, "goal")
        single_title(data["goal"])
    if "columns" in data:
        names = data["columns"]
        _require(isinstance(names, list) and len(names) == 2 and all(isinstance(n, str) and n.strip() for n in names), "columns")
        single_title(*names)
    if "roles" in data:  # Which column is the answer key and which one is what runs today.
        roles = data["roles"]
        _require(isinstance(roles, list) and len(roles) == 2 and all(isinstance(r, str) and r in ROLES for r in roles), "roles")
    by_id = {v["id"]: v for v in views}
    source = by_id.get(data["source"])
    _require(source and source["scope"] == "main", "source")
    if "tasks" in data:  # What each row asked for, in the source's order.
        tasks = data["tasks"]
        _require(isinstance(tasks, list) and len(tasks) == source["count"] and all(isinstance(t, str) and t.strip() for t in tasks), "tasks")
    if "types" in data:  # The kind of task each row belongs to: rows of one kind share their prompt.
        types = data["types"]
        _require("tasks" in data and isinstance(types, list) and len(types) == source["count"] and all(isinstance(t, str) and t.strip() for t in types), "types")
        single_title(*types)
    if "answers" in data:  # standard: one right conclusion. expected: one good answer, others may be as good.
        kinds = data["answers"]
        _require("tasks" in data and isinstance(kinds, list) and len(kinds) == source["count"] and all(isinstance(k, str) and k in KINDS for k in kinds), "answers")
    if "tags" in data:  # False when the questions do not ask for tags: naming a tag is a task of its own.
        _require(isinstance(data["tags"], bool), "tags")
    if "originals" in data:  # Word for word from a question, so nobody rewrites what was asked.
        originals = data["originals"]
        asked = [q["instruction"] for q in data.get("questions", []) if isinstance(q, dict) and isinstance(q.get("instruction"), str)]
        _require("tasks" in data and isinstance(originals, list) and len(originals) == source["count"] and all(
            isinstance(parts, list) and parts and all(isinstance(p, str) and p.strip() and any(p in text for text in asked) for p in parts)
            for parts in originals), "originals")
    if "choice" in data:
        _texts(data, "choice")
    preferences = _items(data, "preferences")
    questions = _items(data, "questions")
    results = _items(data, "results")
    candidates = _items(data, "candidates")
    for item in [*preferences.values(), *questions.values()]:
        rows = item.get("rows", [])
        _require(isinstance(rows, list) and all(type(i) is int and 1 <= i <= source["count"] for i in rows)
                 and len(set(rows)) == len(rows), "rows")
    for item in preferences.values():
        _texts(item, "criterion", "reason")
        _require(item.get("state") in ("draft", "confirmed"), "state")
        if item["state"] == "confirmed" or "confirmation" in item:
            _texts(item, "confirmation")
    if questions or "benchmark" in data:
        _texts(data, "benchmark")
    for item in questions.values():
        _texts(item, "criteria", "expectation", "delivery", "instruction")
        if item.get("preferences") != []:  # A question need not come from a preference: its criteria are written by SuperEval.
            _refs(item, "preferences", preferences)
        _require(item.get("split") in ("train", "dev", "test", "holdout", "unsplit"), "split")
        _require(item.get("mode") in ("scored", "arena"), "mode")
    for item in results.values():
        _texts(item, "view", "note", "kind")
        view = by_id.get(item["view"])
        _require(view and item["kind"] in ("replay", "run", "business", "acceptance"), "view")
        _require(view["scope"] != "audit" or item["kind"] == "replay", "kind")
        if item["kind"] != "business":
            _refs(item, "questions", questions)
        if item["kind"] == "acceptance":
            _require(all(questions[k]["split"] in ("holdout", "test") for k in item["questions"]), "acceptance")
        if "side" in item:
            _require(type(item["side"]) is int and item["side"] in (0, 1), "side")
        if "make" in item:  # What produced this side of the view. It follows the run into every table that shows it.
            make = item["make"]
            _require("side" in item and isinstance(make, dict) and make and make.keys() <= set(MAKE), "make")
            _texts(make, *make)
            single_title(*make.values())
        if "pack" in item:  # What was added to the agent for this run, by the names of the view's artifacts. Empty: nothing was.
            pack = item["pack"]
            _require("prompt" in item.get("make", {}) and isinstance(pack, list) and all(isinstance(n, str) and n.strip() for n in pack) and len(set(pack)) == len(pack), "pack")
        if "previous" in item:
            _require(item["kind"] == "replay" and "scores" in item, "previous")
        for name in ("scores", "previous"):
            if name not in item:
                continue
            scores = item[name]
            _require(item["kind"] != "business" and isinstance(scores, list) and len(scores) == len(item["questions"])
                     and all(type(s) in (float, int) and 0 <= s <= 1 for s in scores)
                     and all(questions[k]["mode"] == "scored" for k in item["questions"]), name)
    for item in candidates.values():
        _texts(item, "change", "result", "artifact")
        _require(item["result"] in results and results[item["result"]]["kind"] == "run", "result")
    for item in _items(data, "acceptance").values():
        _texts(item, "candidate", "result", "note")
        _require(item["candidate"] in candidates and item["result"] in results
                 and results[item["result"]]["kind"] == "acceptance", "acceptance")
        _require(item.get("decision") in ("pending", "adopted", "rejected"), "decision")
        if item["decision"] != "pending" or "confirmation" in item:
            _texts(item, "confirmation")


def one_question_a_row(data: dict) -> None:
    """A row is one question: sent alone, answered alone, run again alone. Tables saved before this rule still open."""
    own: dict[int, dict] = {}
    for question in data.get("questions", []):
        rows = question.get("rows", [])
        if len(rows) > 1 or any(n in own for n in rows):
            raise invalid_input(_("Question {id} covers more than one row, or shares one. Give every row its own question and send each alone.").format(id=question["id"]))
        own.update(dict.fromkeys(rows, question))
    # What a row opens to is all that was sent for it, not a part of a longer delivery.
    for number, parts in enumerate(data.get("originals", []), 1):
        if number in own and "\n\n".join(parts).strip() != own[number]["instruction"].strip():
            raise invalid_input(_("Row {row} must show the whole instruction of its question").format(row=number))


def standard_first(data: dict) -> None:
    """Every question starts from an answer to hold others to. It is a draft until the person calls it good, and can be replaced at any time."""
    if (data.get("roles") or [None])[0] != "answer":
        raise invalid_input(_('Put the standard or expected answers in the left column and write "roles": ["answer", "current"]. Any version can be the draft.'))


def save_workflow(root: Path, task: str, data: dict, views: list[dict]) -> None:
    from .comparison import identity, read, with_artifacts
    validate_task(task)
    validate(data, [v for v in views if v.get("task_id") == task])
    one_question_a_row(data)
    standard_first(data)
    for item in data.get("results", []):
        if item.get("pack"):  # A name that leads to nothing would open an empty page.
            page = read(root, item["view"])
            _require(page and set(item["pack"]) <= {a["name"] for a in json.loads(with_artifacts(root, page)).get("artifacts", [])}, "pack")
    key = identity(json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False))

    def put(found: dict) -> None:
        plans = found.setdefault("plans", [])
        if all(one["id"] != key for one in plans):
            plans.append({"id": key, "saved": int(time.time()), "plan": data})
    change(root, task, put)


def workflow(root: Path, task: str, views: list[dict], revision: str | None = None) -> dict | None:
    validate_task(task)
    plans = record(root, task).get("plans", [])
    if not plans:
        # A new task has real outputs before anyone has expressed a preference.
        items = [v for v in views if v.get("task_id") == task]
        first = next((v for v in items if v["scope"] == "main"), None)
        if not first or revision not in (None, first["id"]):
            return None
        return {"source": first["id"], "revision": first["id"], "revisions": [],
                "results": [{"id": v["id"], "kind": "business", "view": v["id"],
                             "title": v["columns"][2], "note": v.get("change") or ""}
                            for v in items if v["scope"] == "validation"]}
    found = next((one for one in reversed(plans) if revision in (None, one["id"])), None)
    if not found:
        return None
    try:
        validate(found["plan"], [v for v in views if v.get("task_id") == task])
    except (CliError, ValueError, TypeError, KeyError):
        return None
    return {**found["plan"], "revision": found["id"], "revisions": [{"id": one["id"], "saved": one["saved"]} for one in reversed(plans)]}

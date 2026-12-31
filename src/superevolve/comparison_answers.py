"""Which answer stands as the standard one of each question, and every answer it has had.

The standard column opens with the answers of one version. From there each question goes its own way: an
answer rated good stays, whatever version comes next, and one rated bad makes way for another good one or
for a new one SuperEval writes. Only answers move here: criteria and scores are kept apart."""
from __future__ import annotations

import contextlib
import hashlib
import json
import threading
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx

from .comparison_ratings import VALUES, _keep, _kept, now, replies, told, write
from .comparison_sync import headers

ROUTE = "/v1/answers"
SECONDS = 150.0  # The service gives the model 120.
SOON = 5.0
SHOWN = {"done": "done", "writing": "writing", "failed": "stalled"}
_turn = threading.RLock()


def content(row: dict, side: str) -> dict:
    meta = row.get(f"{side}_meta") or {}
    return {"text": row[side], **{k: meta[k] for k in ("description", "tags") if meta.get(k)}}


def answer_id(answer: dict) -> str:
    return hashlib.sha256(json.dumps(answer, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def identity(answer: dict, reply: str) -> str:
    """The id of an answer in a cell. reply is what ratings know it by, which has the files it came with."""
    return answer_id(answer if reply == answer["text"] else {**answer, "reply": reply})


def _path(root: Path, task: str) -> Path:
    return root / "answers" / (task + ".json")


def _state(root: Path, task: str) -> dict:
    """written: by question and the id replaced. marks: by "<question>/<answer>", when that one was put back from the history.
    chosen: by question, the last put back."""
    found: Any = None
    path = _path(root, task)
    if not path.is_symlink():
        with contextlib.suppress(OSError, ValueError):
            found = json.loads(path.read_text(encoding="utf-8"))
    found = found if isinstance(found, dict) else {}
    state: dict[str, dict] = {name: found[name] if isinstance(found.get(name), dict) else {} for name in ("written", "marks")}
    if "marks" not in found:  # Kept by question before the workspace had them with the table.
        state["marks"] = {f"{key}/{one['answer_id']}": {"chosen": True, "marked_at": one["marked_at"]} for key, one in (found.get("chosen") or {}).items()}
    state["chosen"] = {}
    for name, one in sorted(state["marks"].items(), key=lambda item: item[1]["marked_at"]):
        if one["chosen"]:
            key, _slash, answer = name.partition("/")
            state["chosen"][key] = {"answer_id": answer, "marked_at": one["marked_at"]}
    return state


def _save(root: Path, task: str, state: dict) -> None:
    write(_path(root, task), {name: state[name] for name in ("written", "marks")})


def marks(root: Path, task: str) -> dict[str, dict]:
    """What the workspace keeps of the answers put back."""
    return _state(root, task)["marks"]


def take_marks(root: Path, task: str, given: Mapping[str, dict]) -> None:
    with _turn:
        state = _state(root, task)
        for name, one in given.items():
            if one["marked_at"] >= state["marks"].get(name, {}).get("marked_at", ""):
                state["marks"][name] = one
        _save(root, task, state)


def _reply(task: str, original: str, answer: dict, reply: str) -> dict:
    return {"task_id": task, "original": original, "reply": reply, "description": answer.get("description"), "tags": answer.get("tags", [])}


class Answers:
    """Every answer to each question of one task, as its saved tables, its ratings and the written ones have them."""

    def __init__(self, root: Path, task: str) -> None:
        from .comparison import BLANK, read, versions
        from .comparison_tasks import task_views
        from .comparison_workflow import workflow
        self.root, self.task, self.keys = root, task, []
        self.plan: dict | None = None
        views = task_views(versions(root), task)
        plan = workflow(root, task, views) if views else None
        source = next((v for v in views if plan and v["id"] == plan["source"]), None)
        if not plan or not source or not source.get("case_keys") or (plan.get("roles") or [None])[0] != "answer":
            return
        self.plan, self.keys, self.state = plan, source["case_keys"], _state(root, task)
        self.found: dict[str, dict[str, dict]] = {key: {} for key in self.keys}
        self.first: dict[str, str] = {}
        self.originals: dict[str, str] = {}
        for view in [source, *(v for v in views if v is not source)]:
            page = read(root, view["id"]) if view.get("case_keys") else None
            known = replies(root, view["id"]) if page else []
            for number, (key, row, named) in enumerate(zip(view["case_keys"], json.loads(page)["rows"], known, strict=True) if page else (), 1):
                if key not in self.found:
                    continue
                self.originals.setdefault(key, row["original"])
                for side in ("before", "after"):
                    if row[side].strip() and named[side] != BLANK and not row.get(side + "_missing"):  # Yet to be answered is no answer.
                        one = self._add(key, content(row, side), row["original"], view["saved"] / 1_000_000, named[side])
                        one["cells"].append({"id": view["id"], "row": number, "side": side})
                        if view is source and side == "before":
                            self.first[key] = one["id"]
        for key, replaced in self.state["written"].items():
            for written in replaced.values() if key in self.found else ():
                if written["state"] == "done":
                    self._add(key, written["answer"], self.originals[key], datetime.fromisoformat(written["updated_at"]).timestamp())
        for name, one in self.state["marks"].items():  # Before ratings were kept by reply, a mark had the rating of an answer in no table.
            key, _slash, answer = name.partition("/")
            held = self.found.get(key, {}).get(answer)
            if held and "rating" in one and one["marked_at"] > held["rated_at"]:
                held.update(rating=one["rating"], rated_at=one["marked_at"], reason=one.get("reason"))

    def _add(self, key: str, answer: dict, original: str, saved: float, reply: str | None = None) -> dict:
        reply = answer["text"] if reply is None else reply
        at = identity(answer, reply)
        one = self.found[key].setdefault(at, {"id": at, "answer": answer, "reply": reply, "saved": saved, "cells": [], "originals": [], "rating": None, "rated_at": "", "reason": None})
        one["saved"] = min(one["saved"], saved)
        if original not in one["originals"]:
            one["originals"].append(original)
            kept = _kept(self.root, _reply(self.task, original, answer, reply))
            if kept and kept["rated_at"] > one["rated_at"]:
                one.update(rating=kept["value"], rated_at=kept["rated_at"], reason=kept.get("reason"))
        return one

    def current(self, key: str) -> tuple[str | None, str | None]:
        """The answer that stands, and where its replacement is when it is a bad one."""
        found, chosen = self.found[key], self.state["chosen"].get(key)
        good = sorted((one["rated_at"], one["id"]) for one in found.values() if one["rating"] == "good")
        events = [(at, one, False) for at, one in good]
        if chosen and chosen["answer_id"] in found:
            events.append((chosen["marked_at"], chosen["answer_id"], True))
        at = self.first.get(key)
        for _when, one, put_back in sorted(events):
            if put_back or not at or found[at]["rating"] != "good":
                at = one
        if at and found[at]["rating"] == "bad" and good:
            at = good[-1][1]
        seen = set()
        while at and found[at]["rating"] == "bad" and at not in seen:
            seen.add(at)
            written = self.state["written"].get(key, {}).get(at)
            if not written or written["state"] != "done":
                return at, SHOWN[written["state"]] if written else "missing"
            at = answer_id(written["answer"])
        return at, None

    def if_bad(self, key: str) -> str:
        """What rating the standing answer bad leads to: a good one, one written before, or having one written."""
        at, _state = self.current(key)
        if not at:
            return "rewrite"
        one, chosen = self.found[key][at], self.state["chosen"]
        kept, one["rating"] = one["rating"], "bad"
        self.state["chosen"] = {**chosen, key: {"answer_id": at, "marked_at": "9999"}}
        try:
            following, state = self.current(key)
            return "rewrite" if state or not following else "good" if self.found[key][following]["rating"] == "good" else "written"
        finally:
            one["rating"], self.state["chosen"] = kept, chosen

    def shown(self) -> dict[str, dict]:
        items = {}
        for key in self.keys:
            at, state = self.current(key)
            items[key] = {"current": at, **({"state": state} if state else {}), "if_bad": self.if_bad(key), "history": [
                {"id": one["id"], **one["answer"], "saved": one["saved"], "cells": one["cells"], **{k: one[k] for k in ("rating", "reason") if one[k]}}
                for one in sorted(self.found[key].values(), key=lambda one: one["saved"], reverse=True)]}
        return items

    def asking(self, key: str, replaced: str) -> dict | None:
        """What SuperEval writes another answer from: what was bad here, and what was good elsewhere."""
        from .comparison_rubrics import asked
        question = (asked(self.root, self.task) or {}).get(key)
        if not question or not self.plan or replaced not in self.found[key]:
            return None
        bad = sorted((one for one in self.found[key].values() if one["rating"] == "bad" and one["id"] != replaced), key=lambda one: one["rated_at"])
        tasks = self.plan.get("tasks") or [self.originals[k] for k in self.keys]
        liked = []
        for other, name in zip(self.keys, tasks, strict=True):
            at, _state = self.current(other)
            if other != key and at and self.found[other][at]["rating"] == "good":
                liked.append({"question": name[:2000], "answer": self.found[other][at]["answer"]})
        return {"task_id": self.task, "question": question["question"], **({"goal": question["goal"]} if question.get("goal") else {}),
                "rejected": [{**one["answer"], **({"reason": one["reason"]} if one["reason"] else {})} for one in [*bad[-9:], self.found[key][replaced]]], "liked": liked[:8]}


def confirmed(root: Path, task: str, questions: Mapping[str, dict]) -> dict[str, dict]:
    """The questions whose standard answer the person called good, each with that answer: criteria are written from it."""
    answers = Answers(root, task)
    ready: dict[str, dict] = {}
    if not answers.plan:  # A table saved before it had to have a standard column.
        return ready
    for key, question in questions.items():
        at = answers.current(key)[0] if key in answers.found else None
        if at and answers.found[key][at]["rating"] == "good":
            held = answers.found[key][at]["answer"]
            told_already = (held, answers.found[key].get(answers.first.get(key, ""), {}).get("answer"))
            others = [one for one in question["answers"] if {k: v for k, v in one.items() if k != "rating"} not in told_already]
            ready[key] = {**question, "answers": [{**held, "rating": "good"}, *others]}
    return ready


def mark(root: Path, task: str, key: object, answer: object, *, value: object = None, reason: object = None, choose: bool = False) -> bool:
    """Rate an answer, or put it back from the history: a bad one put back is no longer bad."""
    with _turn:
        answers = Answers(root, task)
        one = answers.found[key].get(answer) if isinstance(key, str) and isinstance(answer, str) and answers.plan and key in answers.found else None
        if not one or value not in (*VALUES, None) or not told(reason):
            return False
        at = now()
        if choose:
            value, reason = None if one["rating"] == "bad" else one["rating"], None
        # Rating the answer that stands keeps the question on it: only a bad one moves on, and never to an older unrated one.
        if choose or answers.current(key)[0] == answer:
            answers.state["marks"][f"{key}/{answer}"] = {"chosen": True, "marked_at": at}
            _save(root, task, answers.state)
        if not choose or value != one["rating"]:
            for original in one["originals"]:
                _keep(root, _reply(task, original, one["answer"], one["reply"]), value, at, reason)  # type: ignore[arg-type]
        return True


def sync(root: Path, task: str, place: Mapping[str, str], client: httpx.Client) -> bool:
    """Take the answers the workspace has written. False when it could not be asked."""
    if not place:
        return False
    try:
        reply = client.get(place["eval"] + ROUTE, params={"task_id": task}, headers=headers(place), timeout=SOON)
        given = reply.raise_for_status().json()["answers"]
        with _turn:
            state = _state(root, task)
            for one in given:
                state["written"].setdefault(one["question_id"], {})[one["replaces"]] = {k: one[k] for k in ("state", "answer", "updated_at") if k in one}
            _save(root, task, state)
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return False
    return True


def replace(root: Path, task: str, key: str, place: Mapping[str, str], client: httpx.Client) -> tuple[bool, str | None]:
    """Have the bad answer that stands replaced. Whether it was, and the code of the reason it was not."""
    answers = Answers(root, task)
    if not answers.plan or key not in answers.found:
        return False, "not_found"
    at, state = answers.current(key)
    if not at or not state:
        return True, None  # Another good answer stands already.
    body, code = answers.asking(key, at), None
    if not body:
        return False, "not_found"
    for _attempt in range(2):
        try:
            reply = client.put(f"{place['eval']}{ROUTE}/{key}/{at}/replacement", headers=headers(place), json=body, timeout=SECONDS)
            given: Any = reply.json()
            if reply.status_code == 200:
                with _turn:
                    kept = _state(root, task)
                    kept["written"].setdefault(key, {})[at] = {k: given[k] for k in ("state", "answer", "updated_at") if k in given}
                    _save(root, task, kept)
                return given["state"] == "done", None
            code = given["error"].get("code")
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            code = None
            continue
        if reply.status_code < 500:
            break
    return False, code

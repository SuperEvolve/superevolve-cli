"""How far each answer of a saved table meets the criteria of its question. SuperEval has a model judge it, and keeps it.

By the answer's content: the same answer in another table is not paid for again, another version's answer is judged on its own."""
from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

import httpx

from .comparison_answers import Answers, answer_id, content, standard
from .comparison_rubrics import ROUTE, SHOWN, asked
from .comparison_sync import headers


def answers(root: Path, task: str, comparison: object, side: object) -> dict[str, dict] | None:
    """What SuperEval judges, by question and answer id; nothing when the task has no such table to read."""
    from .comparison import read, versions
    from .comparison_tasks import task_views
    view = next((v for v in task_views(versions(root), task) if v["id"] == comparison), None) if side in ("before", "after") else None
    questions = asked(root, task) if view and view.get("case_keys") else None
    page = read(root, view["id"]) if view and questions else None
    if not view or not questions or not page:
        return None
    # The standard column has each question's own answer, not one version's.
    kept = standard(root, task, view["id"]) if side == "before" else {}
    known = getattr(Answers(root, task), "found", {}) if side == "before" else {}
    found = {}
    for key, row in zip(view["case_keys"], json.loads(page)["rows"], strict=True):
        if key in questions and row[side].strip():
            answer = kept.get(key) or content(row, str(side))
            at, summary = answer_id(answer), questions[key].get("item", {}).get("summary")
            # The criteria are held to the standard answer, unless the person turned it down.
            checked = at in known.get(key, {}) and known[key][at]["rating"] != "bad"
            found[f"{key}/{'check' if checked else 'scores'}/{at}"] = {
                **{k: questions[key][k] for k in ("question", "goal") if k in questions[key]}, "answer": answer, **({"summary": summary} if checked and summary else {})}
    return found


def standing(root: Path, task: str) -> dict[str, dict]:
    """The standard answers the criteria are held to, in the table the task is judged by."""
    plan = getattr(Answers(root, task), "plan", None)
    found = answers(root, task, plan["source"], "before") if plan else None
    return {path: body for path, body in (found or {}).items() if "/check/" in path}


def _listed(place: Mapping[str, str], task: str, client: httpx.Client) -> list[dict]:
    answer = client.get(f"{place['eval']}{ROUTE}/scores", params={"task_id": task}, headers=headers(place))
    return answer.raise_for_status().json()["scores"]


def history(place: Mapping[str, str], task: str, client: httpx.Client) -> dict[str, int]:
    """The score of every answer the task has had, by question and answer id."""
    return {f"{one['question_id']}/{one['answer_id']}": one["score"] for one in _listed(place, task, client) if one["state"] == "done"}


def scores(place: Mapping[str, str], task: str, judged: Mapping[str, dict], client: httpx.Client) -> dict[str, dict]:
    """By question. An answer without an entry has not been scored."""
    wanted = {(path.split("/")[0], path.split("/")[-1]) for path in judged}
    return {one["question_id"]: {"state": SHOWN.get(one["state"], "writing"), "answer": one["answer_id"], **({"score": one["score"], "scores": one["scores"]} if one["state"] == "done" else {})}
            for one in _listed(place, task, client) if (one["question_id"], one["answer_id"]) in wanted}

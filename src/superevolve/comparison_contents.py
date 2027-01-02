"""What a saved table says, row by row: the task, the standard answer, the answers of every column, criteria and scores.
An agent asked about "the rows that use this word" reads this and nothing else."""
from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

import httpx

from .comparison import read
from .comparison_answers import Answers
from .comparison_outputs import STANDARD, outputs, with_outputs
from .comparison_rubrics import rubrics, saved_benchmark
from .comparison_scores import _listed

HEAD = 300  # Of a file, when every row is given.
LONG = 1500  # Characters of an answer given when every row is; one row asked for by number has its answers whole.


def columns(answers: Answers) -> list[dict]:
    """The actual answers' columns: each version once, by its newest run, as `cells` (view and side) of the saved tables."""
    from .comparison import versions
    from .comparison_tasks import task_views
    source = (answers.plan or {})["source"]
    views = [view for view in task_views(versions(answers.root), answers.task) if view["scope"] != "audit" and view.get("case_keys")]
    found: dict[str, dict] = {}
    for view in sorted(views, key=lambda view: view["id"] != source):
        for at, side in enumerate(("before", "after")):
            if view["id"] == source and side == "before":  # It is the standard column.
                continue
            cell = {"id": view["id"], "side": side}
            filled = {key for key, each in answers.found.items() for one in each.values() for where in one["cells"] if cell.items() <= where.items()}
            handed = any(name.endswith("." + side) and one.get("files") for name, one in outputs(answers.root, view["id"]).items())
            about = (view.get("about") or [None, None])[at]
            run = str((view.get("runs") or [{}, {}])[at].get("id", ""))
            if (filled or handed) and not run.startswith(("draft-", "expected-")):
                found.setdefault(about or view["columns"][at + 1], {"name": view["columns"][at + 1], **({"about": about} if about else {}), **cell})
    return list(found.values())


def shown(answers: Answers) -> dict[tuple[str, str], str]:
    """Every answer the table shows, by question and answer: the standard one's name is "standard"."""
    told = {}
    for column in columns(answers):
        for key, each in answers.found.items():
            for at, one in each.items():
                if any(where["id"] == column["id"] and where["side"] == column["side"] for where in one["cells"]):
                    told.setdefault((key, at), column["name"])
    for key in answers.keys:
        if current := answers.current(key)[0]:
            told[key, current] = "standard"
    return told


def contents(root: Path, task: str, view: str, page: dict, place: Mapping[str, str], rows: list[int] | None = None) -> dict:
    """`rows` are row numbers from 1; every row when left out. Scores and criteria need the account they are kept in."""
    answers = Answers(root, task)
    if not answers.plan:
        told = with_outputs(root, view, page)
        return {"columns": page["columns"], "rows": [{"row": at, **told[at - 1]} for at in rows or range(1, len(told) + 1)]}
    held: dict[str, dict] = {}
    scores: dict[tuple[str, str], dict] = {}
    reached, saved = True, None
    if place:
        try:
            with httpx.Client(timeout=15) as client:
                held = {key: one for key, one in rubrics(place, task, client).items() if one["state"] == "done"}
                scores = {(one["question_id"], one["answer_id"]): one for one in _listed(place, task, client) if one["state"] == "done"}
                saved = saved_benchmark(place, task, client)
        except (httpx.HTTPError, ValueError, KeyError):
            reached = False
    shows, names = columns(answers), answers.plan.get("tasks")
    drafted = {one["original"]: one.get("criteria") for one in with_outputs(root, view, page)}
    seen: dict[str, dict[str, dict]] = {}

    def left(key: str, where: dict, side: str) -> dict:
        """What is in a cell beside its words: the files handed in, and the score the evaluation gave."""
        if where["id"] not in seen:
            whole = page if where["id"] == view else json.loads(read(root, where["id"]) or '{"rows": []}')
            seen[where["id"]] = {one["original"]: one for one in with_outputs(root, where["id"], whole)}
        one = seen[where["id"]].get(answers.originals[key], {}).get(side + "_output") or {}
        files = [{**{k: file[k] for k in ("name", "size") if k in file}, **({"head": file["head"] if rows else file["head"][:HEAD]} if file.get("head") else {})} for file in one.get("files") or []]
        return {**({"files": files} if files else {}), **({"score": one["score"]} if one.get("score") is not None else {}), **({"scores": [each["score"] for each in one["scores"]]} if one.get("scores") else {})}

    def answer(key: str, at: str) -> dict:
        one, text = answers.found[key][at], answers.found[key][at]["answer"]["text"]
        judged = scores.get((key, at))
        return {"id": at, "text": text if rows or len(text) <= LONG else text[:LONG], **({"cut": len(text)} if not rows and len(text) > LONG else {}),
                **{k: one[k] for k in ("rating", "reason") if one[k]},
                **({"score": judged["score"], "scores": [s["score"] for s in judged["scores"]]} if judged else {})}

    told = []
    for number in rows or range(1, len(answers.keys) + 1):
        key = answers.keys[number - 1]
        current = answers.current(key)[0]
        row: dict = {"row": number, "task": names[number - 1] if names else answers.originals[key]}
        if names and rows:
            row["original"] = answers.originals[key]
        row["standard"] = {**(answer(key, current) if current else {}), **{k: one for k, one in left(key, {"id": view}, STANDARD).items() if k == "files"}} or None
        row["actual"] = []
        for one in shows:
            more, said = left(key, one, one["side"]), [at for at, had in answers.found[key].items() if any(where["id"] == one["id"] and where["side"] == one["side"] for where in had["cells"])]
            row["actual"] += [{"column": one["name"], **more, **answer(key, at)} for at in said] or ([{"column": one["name"], **more}] if more else [])
        row["criteria"] = [one["text"] for one in held[key]["criteria"]] if key in held else drafted.get(answers.originals[key]) or []
        told.append(row)
    return {"columns": [{k: one[k] for k in ("name", "about") if k in one} for one in shows], "rows": told, **({"benchmark": saved} if saved else {}), **({} if reached else {"scores_reached": False})}

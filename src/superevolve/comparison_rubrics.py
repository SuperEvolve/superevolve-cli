"""What a good answer to each question must do. SuperEval writes it from the question and its answers, and keeps it.

By question, not by version: the next version is held to the same criteria. This computer only asks."""
from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import httpx

from .comparison_sync import headers

ROUTE = "/v1/criteria"
AT_ONCE = 4
DEEPSEEK_AT_ONCE = 30
SECONDS = 150.0  # The service gives the model 120.
SHOWN = {"done": "done", "writing": "writing", "failed": "stalled"}


def rubrics(place: Mapping[str, str], task: str, client: httpx.Client) -> dict[str, dict]:
    """By question. A question without an entry is still waiting for its turn."""
    answer = client.get(place["eval"] + ROUTE, params={"task_id": task}, headers=headers(place))
    answer.raise_for_status()
    return {one["question_id"]: {"state": SHOWN.get(one["state"], "writing"), **({"criteria": one["criteria"]} if one["state"] == "done" else {})}
            for one in answer.json()["criteria"]}


def questions(plan: dict, rows: list[dict], rated: Mapping[str, str]) -> list[dict]:
    """What the service reads for each row: as it was asked, both answers and how the person rated them."""
    asked = plan.get("originals") or [[t] for t in plan.get("tasks") or [r["original"] for r in rows]]
    # A row extracted from a larger delivery cannot establish that delivery's layout or tool use.
    tasks = plan.get("tasks") if plan.get("originals") else None
    peers: dict[int, list[str]] = {}
    comparisons: dict[int, str] = {}
    if tasks:
        columns = plan.get("columns") or []
        context = []
        if plan.get("choice") and len(columns) == 2:
            context.append(f"整体选择：{plan['choice']}（本题答案顺序为{columns[0]}、{columns[1]}，以本题评价为准）")
        for question in plan.get("questions", []):
            group = question.get("rows", [])
            notes = [*context]
            if question.get("expectation"):
                notes.append("同组预期草稿：" + question["expectation"])
            for n in group:
                peers[n] = [tasks[i - 1] for i in group if i != n]
                if notes:
                    comparisons[n] = "\n".join(notes)
    items = []
    for number, (parts, row) in enumerate(zip(asked, rows, strict=True), 1):
        wishes = [p["criterion"] for p in plan.get("preferences", []) if p.get("state") == "confirmed"
                  and number in p.get("rows", []) and p.get("criterion")]
        answers = []
        for side in ("before", "after"):
            meta, rating = row.get(side + "_meta") or {}, rated.get(f"{number}.{side}")
            if row[side].strip():
                answers.append({"text": row[side], **{k: meta[k] for k in ("description", "tags") if meta.get(k)}, **({"rating": rating} if rating else {})})
        item = {}
        if tasks:
            item = {"item": {"summary": tasks[number - 1], "alternatives": peers.get(number, [])}}
            if number in comparisons:
                item["item"]["comparison"] = comparisons[number]
        items.append({**item, "question": "\n\n".join(parts), "answers": answers,
                      **({"goal": plan["goal"]} if plan.get("goal") else {}), **({"preferences": wishes} if wishes else {})})
    return items


def asked(root: Path, task: str) -> dict[str, dict] | None:
    """The questions of a saved table by their id, or nothing when it has no plan to read them from."""
    from .comparison import read, versions
    from .comparison_ratings import ratings
    from .comparison_tasks import task_views
    from .comparison_workflow import workflow
    saved = task_views(versions(root), task)
    plan = workflow(root, task, saved) if saved else None
    source = next((v for v in saved if plan and v["id"] == plan["source"]), None)
    page = read(root, source["id"]) if source else None
    if not plan or not source or not page or not source.get("case_keys"):
        return None
    return dict(zip(source["case_keys"], questions(plan, json.loads(page)["rows"], ratings(root, source["id"])), strict=True))


def task_examples(asked: Mapping[str, dict]) -> list[dict]:
    """For a table of extracted items, show the common goal and only the answers actually rated."""
    if len(asked) < 2 or not all(q.get("item") for q in asked.values()):
        return []
    return [{"summary": q["item"]["summary"], "rated": [a for a in q["answers"] if a.get("rating")],
             **({"preferences": q["preferences"]} if q.get("preferences") else {})} for q in asked.values()]


async def _parallelism(client: httpx.AsyncClient, place: Mapping[str, str], model: str | None, total: int) -> int:
    if not model and total > AT_ONCE:
        # The panel delegates model selection to the service. The catalog is only a scheduling hint.
        try:
            reply = await client.get(place["eval"] + "/v1/models", headers=headers(place), timeout=5.0)
            offered = reply.raise_for_status().json()["models"]
            model = next((m["id"] for m in offered if m.get("is_default")), None)
        except (httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError):
            return AT_ONCE
    return DEEPSEEK_AT_ONCE if model and "deepseek" in model.lower() else AT_ONCE


async def generate(place: Mapping[str, str], task: str, asked: Mapping[str, dict], *, model: str | None = None,
                   transport: httpx.AsyncBaseTransport | None = None) -> tuple[dict[str, int], str | None, str | None]:
    """Ask for each question's criteria; those written before come back as they are. Returns how many ended how, and why the last one failed, in words and as the code a page can put in its own."""
    count, reason, code, refused = {"done": 0, "writing": 0, "stalled": 0}, None, None, False

    async def one(client: httpx.AsyncClient, key: str, question: dict) -> None:
        nonlocal reason, code, refused
        async with turn:
            for last in (False, True):
                if refused:
                    break
                try:
                    answer = await client.put(f"{place['eval']}{ROUTE}/{key}", headers=headers(place),
                                              json={"task_id": task, **question, **({"model": model} if model else {})})
                    found: Any = answer.json()
                    if answer.status_code == 200:
                        count[SHOWN.get(found["state"], "writing")] += 1
                        return
                    reason, code = found["error"]["message"], found["error"].get("code")
                except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
                    reason, code = type(error).__name__, None
                else:
                    if answer.status_code < 500:  # Every other question would be refused alike, but for its own text.
                        refused = answer.status_code != 400
                        break
                if not last:
                    await asyncio.sleep(1)
            count["stalled"] += 1

    async with httpx.AsyncClient(timeout=SECONDS, transport=transport) as client:
        turn = asyncio.Semaphore(await _parallelism(client, place, model, len(asked)))
        await asyncio.gather(*(one(client, key, question) for key, question in asked.items()))
    return count, reason, code

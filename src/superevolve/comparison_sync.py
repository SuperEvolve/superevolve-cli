"""A rated table is kept in the member's workspace too, so another computer or agent can go on with it.

Only a table its member rated in the page is sent, and only what the page compares: the title, the column
names, each original and both replies with their descriptions and tags, and the ratings. The notes beside
the original, the runs, the attached files and every table nobody rated stay on this computer.

What was not taken stays marked and is sent the next time the page opens or a cell is rated. A mark names
its account, so signing in as somebody else sends nobody else's."""
from __future__ import annotations

import contextlib
import hashlib
import json
import re
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import httpx

from .comparison_ratings import merge, timed, write
from .comparison_tasks import link_task, task_info
from .config import Settings

ROUTE = "/v1/comparisons"
SECONDS = 5.0


def remote(settings: Settings, environ: Mapping[str, str]) -> dict[str, str]:
    """Where the member's tables are kept; {} when not signed in."""
    service = settings.services.get("eval") or settings.api
    if settings.key is None or service is None:
        return {}
    return {"eval": service, "key": settings.key, "workspace": environ.get("SE_WORKSPACE_ID") or ""}


def account(place: Mapping[str, str]) -> str:
    return hashlib.sha256("\n".join((place["eval"], place["key"], place["workspace"])).encode()).hexdigest()


def headers(place: Mapping[str, str]) -> dict[str, str]:
    from . import CLIENT
    return {"authorization": f"Bearer {place['key']}", "x-se-client": CLIENT, **({"x-workspace-id": place["workspace"]} if place["workspace"] else {})}


def content(root: Path, view: str) -> dict | None:
    from .comparison import read, versions
    from .comparison_workflow import workflow
    page, task = read(root, view), task_info(root, view)
    if page is None or not task:
        return None
    data = json.loads(page)
    plan = workflow(root, task["task_id"], versions(root))
    columns = plan["columns"] if plan and plan["source"] == view and plan.get("columns") else data["columns"][1:]

    def reply(row: dict, side: str) -> dict:
        meta = row.get(side + "_meta") or {}
        return {"text": row[side], **{k: meta[k] for k in ("description", "tags") if meta.get(k)}}
    return {"title": task["title"], "columns": [data["columns"][0], *columns],
            "rows": [{"original": row["original"], "before": reply(row, "before"), "after": reply(row, "after")} for row in data["rows"]]}


def digest(task: str, table: dict) -> str:
    return hashlib.sha256(json.dumps({"task_id": task, "content": table}, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _mark(root: Path, view: str) -> Path:
    return root / "ratings" / "sync" / (view + ".json")


def _state(root: Path, view: str) -> dict:
    with contextlib.suppress(OSError, ValueError):
        found = json.loads(_mark(root, view).read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else {}
    return {}


def rated_here(root: Path, view: str, place: Mapping[str, str]) -> None:
    if place:
        write(_mark(root, view), {"account": account(place), "token": uuid.uuid4().hex, "done": False})


def send(root: Path, view: str, place: Mapping[str, str], client: httpx.Client) -> bool:
    """Whether the workspace has this table as it is rated here, sending what it has not taken yet."""
    if not place or not re.fullmatch("[a-f0-9]{64}", view):
        return False
    state = _state(root, view)
    if state.get("account") != account(place):
        return False
    if state.get("done"):
        return True
    table = content(root, view)
    if table is None:
        return False
    task = task_info(root, view)["task_id"]
    try:
        answer = client.put(f"{place['eval']}{ROUTE}/{digest(task, table)}", headers=headers(place), json={"task_id": task, "content": table, "ratings": timed(root, view)})
    except httpx.HTTPError:
        return False
    if answer.status_code != 200:
        return False
    if _state(root, view).get("token") != state["token"]:  # Rated again meanwhile: the next one sends it.
        return False
    write(_mark(root, view), {**state, "done": True})
    return True


def fetch(root: Path, task: str, place: Mapping[str, str], transport: Any = None) -> bool:
    """Bring this task's tables and ratings from the workspace; False when it could not be asked."""
    from .comparison import identity, save, snapshot, versions
    try:
        with httpx.Client(timeout=SECONDS, transport=transport) as client:
            answer = client.get(place["eval"] + ROUTE, params={"task_id": task}, headers=headers(place))
        if answer.status_code != 200:
            return False
        found = answer.json()["comparisons"]
        fresh = not any(v.get("task_id") == task for v in versions(root))
        for one in reversed(found):  # The last rated is saved last, and so opens first.
            table = one["content"]
            if digest(task, table) != one["comparison_id"]:
                continue
            if fresh:
                rows = [{"original": row["original"], **{side: row[side]["text"] for side in ("before", "after")},
                         **{side + "_meta": {"description": row[side]["description"], "tags": row[side].get("tags", [])}
                            for side in ("before", "after") if row[side].get("description")}} for row in table["rows"]]
                page, _count = snapshot({"title": table["title"], "columns": table["columns"], "rows": rows})
                save(root, page, task=task)
                link_task(root, page, task, table["title"])
                write(_mark(root, identity(page)), {"account": account(place), "token": uuid.uuid4().hex, "done": True})
            merge(root, task, table, one["ratings"])
    except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError):
        return False
    return True

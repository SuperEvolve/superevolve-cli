"""A benchmark being written, as the table every other stage shows: its questions, standard answers and criteria.

Nothing of it is saved. The directory is the only copy and is read again each time, so the table follows what is written."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any
from urllib.parse import quote

from .comparison_outputs import HEAD, kind_of
from .draft import PROSE, _said, read_draft
from .i18n import _

VIEW = "draft"
FILES = f"{VIEW}/"


def _criteria(task: dict[str, Any]) -> list[str]:
    lines = [re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", line).strip() for line in task["criteria"].splitlines()]
    return [line for line in [*lines, *(one["text"].strip() for one in task["rubric"])] if line]


def _asked(task: dict[str, Any]) -> str:
    """What the agent is told, then the text it is given to work on."""
    given = [f"**{one['path']}**\n\n" + (one["text"].strip() if one["path"].endswith(".md") else f"````\n{one['text'].rstrip()}\n````") for one in task["given"] if one["text"]]
    return "\n\n".join([task["prompt"], *given])


def _standard(number: int, answer: list[dict[str, Any]]) -> dict[str, Any]:
    """An answer in words is read in the cell; anything else is a file of it."""
    if len(answer) == 1 and answer[0]["text"] and (Path(answer[0]["path"]).suffix.lower() in PROSE or _said(answer[0]["text"]) != answer[0]["text"].strip()):
        return {"reply": _said(answer[0]["text"])}
    files = []
    for one in answer:
        head = None if one["text"] is None else one["text"][:HEAD]
        kind = kind_of(one["path"], head)
        files.append({"name": one["path"], "size": one["size"], "kind": kind, "url": f"/api/comparison/files/{VIEW}/{number}/standard/{quote(one['path'])}",
                      **({"head": head} if head is not None and kind in ("text", "table") else {})})
    return {"files": files}


def drafted(directory: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """The table as the list of saved ones names it, and what is in it."""
    draft, rows = read_draft(directory), []
    for number, task in enumerate(draft["tasks"], 1):
        criteria = _criteria(task)
        rows.append({"original": task["title"] or task["id"], "before": "—", "after": "—", **({"task": asked, **({"name": task["title"]} if task["title"] else {})} if (asked := _asked(task).strip()) else {}),
                     **({"criteria": criteria} if criteria else {}), **({"standard_output": _standard(number, task["answer"])} if task["answer"] else {}),
                     "before_output": {"files": []}, "after_output": {"files": []}})
    columns = [_("Assignment"), _("Before"), _("After")]
    return ({"id": VIEW, "title": draft["title"], "columns": columns, "count": len(rows), "saved": 0, "scope": "main"},
            {"title": draft["title"], "columns": columns, "rows": rows})


def file_of(directory: Path, path: str) -> tuple[bytes, str, str] | None:
    """A file of a standard answer by its place in the table: its bytes, name and kind."""
    parts = path.removeprefix(FILES).split("/", 2)
    tasks = read_draft(directory)["tasks"]
    if len(parts) != 3 or parts[1] != "standard" or not re.fullmatch(r"[1-9][0-9]*", parts[0]) or int(parts[0]) > len(tasks):
        return None
    found = next((one for one in tasks[int(parts[0]) - 1]["answer"] if quote(one["path"]) == parts[2] and one["text"] is not None), None)
    return (found["text"].encode(), found["path"], kind_of(found["path"], found["text"][:HEAD])) if found else None


__all__ = ["FILES", "VIEW", "drafted", "file_of"]

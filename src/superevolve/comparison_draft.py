"""A benchmark being written, as the table every other stage shows: its questions, standard answers and criteria.

drafted() follows the directory and saves nothing. keep() saves it as the table of a task, so its answers can be rated."""

from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import quote

from .comparison_outputs import HEAD, attach_files, kind_of
from .comparison_ratings import write
from .comparison_tasks import link_task, task_views
from .comparison_work import BEFORE, known
from .comparison_workflow import save_workflow, workflow
from .draft import PROSE, _said, read_draft
from .errors import invalid_input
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


def _record(root: Path, task: str) -> Path:
    return root / "drafts" / (task + ".json")


def source_of(root: Path, task: str) -> dict[str, str]:
    """The directory the table of a task was read from, and the table it became. Known on the computer it is on only."""
    found = known(root, "drafts", task)
    return {"directory": found["directory"], "view": found["view"]} if isinstance(found.get("directory"), str) and isinstance(found.get("view"), str) else {}


def name_of(root: Path, directory: Path) -> str:
    """What the table of this directory is called: what it was saved under, else the directory's own name."""
    for one in sorted([*(root / "drafts").glob("*.json"), *(root.parent / BEFORE / "drafts").glob("*.json")]):
        if source_of(root, one.stem).get("directory") == str(directory):
            return one.stem
    return re.sub(r"[^a-z0-9]+", "-", directory.name.lower()).strip("-")


def keep(root: Path, directory: Path, task: str) -> str:
    """Save the benchmark in this directory as the table of a task, and return its page. Read again unchanged, it is the
    same table, with whatever has been added to it since; an answer that was rated keeps its rating as long as it stands."""
    from .comparison import BLANK, identity, read, save, snapshot, versions
    draft = read_draft(directory)
    lacking = [one["id"] for one in draft["tasks"] if not one["prompt"]]
    if lacking:
        raise invalid_input(_("These tasks have no question yet (instruction.md): {tasks}").format(tasks=_(", ").join(lacking)))
    names = [one["title"] or one["id"] for one in draft["tasks"]]
    rows, cases = [], []
    with tempfile.TemporaryDirectory(prefix="se-draft-") as scratch:
        for number, one in enumerate(draft["tasks"], 1):
            place = Path(scratch) / str(number)
            place.mkdir()
            (place / "asked.md").write_text(_asked(one), encoding="utf-8")
            shown = _standard(number, one["answer"]) if one["answer"] else {}
            more: dict[str, Any] = {"case": one["id"], "name": names[number - 1], "task": str(place / "asked.md"), "after": {"files": []}}
            if "files" in shown:
                files = []
                for at, file in enumerate(one["answer"]):
                    path = place / str(at) / Path(file["path"]).name
                    path.parent.mkdir()
                    beside = directory / one["id"] / "solution" / file["path"]
                    path.write_bytes(file["text"].encode() if file["text"] is not None else beside.read_bytes())
                    files.append(str(path))
                more["before"] = {"files": files}
            elif not shown:
                more["before"] = {"files": []}
            if criteria := _criteria(one):
                more["criteria"] = criteria
            cases.append(more)
            # The words of its files too: criteria are written from what an answer says.
            words = [file["text"].strip() for file in one["answer"] if file["text"]]
            told = shown.get("reply") or (words[0] if len(one["answer"]) == len(words) == 1 else "\n\n".join(f"**{file['path']}**\n\n{file['text'].strip()}" for file in one["answer"] if file["text"]))
            rows.append({"original": one["id"], "before": told or BLANK, "after": BLANK})
        mark = identity(json.dumps([rows, [_asked(one) for one in draft["tasks"]], [one["answer"] for one in draft["tasks"]]], ensure_ascii=False))[:12]
        columns = [_("Expected answer"), _("Next run")]
        page, _count = snapshot({"title": draft["title"], "columns": [_("Assignment"), *columns], "rows": rows, "case_ids": [one["id"] for one in draft["tasks"]],
                                 "runs": [{"id": f"draft-{mark}"}, {"id": f"next-{mark}"}]})
        view, known = identity(page), source_of(root, task)
        saved = task_views(versions(root), task)
        if known and known["directory"] != str(directory):
            raise invalid_input(_("{task} is the table of {directory}. Give this one another name with --name.").format(task=task, directory=known["directory"]))
        if saved and not known:
            raise invalid_input(_("There is a table named {task} already. Give this one another name with --name.").format(task=task))
        if known.get("view") == view and (plan := workflow(root, task, saved)) and (kept := read(root, plan["source"])):
            handed = {one["id"]: one["hands_in"] for one in draft["tasks"] if one["hands_in"] is not None}
            asks = [{**{key: value for key, value in one.items() if key != "hands_in"}, **({"hands_in": handed[one["id"]]} if one["id"] in handed else {})} for one in plan.get("questions", [])]
            if asks != plan.get("questions", []):
                save_workflow(root, task, {**{key: value for key, value in plan.items() if key not in ("revision", "revisions")}, "questions": asks}, saved)
            return kept
        save(root, page, task=task)
        link_task(root, page, task, draft["title"])
        attach_files(root, view, {"rows": cases, "runs": [{"id": f"draft-{mark}", "name": columns[0], "about": _("Written with the question")},
                                                           {"id": f"next-{mark}", "name": columns[1], "about": _("Yet to run")}]}, Path(scratch))
    questions = [{"id": one["id"], "title": name, "criteria": one["criteria"].strip() or _("Written by SuperEval once the answer is confirmed"), "expectation": _("The expected answer"),
                  "delivery": _("The agent's reply") if one["hands_in"] == [] else _(", ").join(one["hands_in"] or []) or _("The agent's reply, or the files the question asks for"),
                  **({"hands_in": one["hands_in"]} if one["hands_in"] is not None else {}), "instruction": _asked(one), "preferences": [], "split": "unsplit", "mode": "scored", "rows": [number]}
                 for number, (one, name) in enumerate(zip(draft["tasks"], names, strict=True), 1)]
    save_workflow(root, task, {"source": view, "roles": ["answer", "current"], "benchmark": task, "columns": columns, "tasks": names, "originals": [[one["instruction"]] for one in questions],
                               "answers": ["expected"] * len(rows), "tags": False, "questions": questions}, task_views(versions(root), task))
    write(_record(root, task), {"directory": str(directory), "view": view})
    return page


__all__ = ["FILES", "VIEW", "drafted", "file_of", "keep", "name_of", "source_of"]

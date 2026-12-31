"""What a benchmark being written says, read from its directory for the page beside the conversation:
for each task what the agent is asked, what it is given, the answer the reference solution hands in and
how it is graded. Only the text a person reviews is taken, never the scripts that grade it."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Any

from .i18n import _
from .reference_solution import Handed, handed_in

TASKS = 200
FILES = 40
TEXT_BYTES = 200_000
PROSE = (".md", ".txt")


def _text(path: Path) -> str | None:
    """The file's text; None when it is not text, too large, or a link to somewhere else."""
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > TEXT_BYTES:
            return None
        text = path.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return None
    return None if "\0" in text else text


def _files(directory: Path, keep: tuple[str, ...] | None = None) -> list[dict[str, Any]]:
    if directory.is_symlink() or not directory.is_dir():
        return []
    found = []
    for path in sorted(directory.rglob("*")):
        inside = path.relative_to(directory)
        if len(found) == FILES or any(part.startswith(".") for part in inside.parts) or path.is_symlink() or not path.is_file():
            continue
        if keep is None or path.suffix.lower() in keep:
            found.append({"path": inside.as_posix(), "size": path.stat().st_size, "text": _text(path)})
    return found


def _toml(path: Path) -> dict[str, Any]:
    try:
        return tomllib.loads(_text(path) or "")
    except tomllib.TOMLDecodeError:  # half written: the next look has it whole
        return {}


def answers(task: Path) -> list[Handed]:
    """The files the reference solution of a task hands in."""
    folder = task / "solution"
    beside = {one["path"]: one["text"] for one in _files(folder) if one["path"] != "solve.sh"}
    others = "\n".join(text for name, text in beside.items() if text and name.endswith((".py", ".sh")))
    return handed_in(_text(folder / "solve.sh") or "", _text(task / "instruction.md") or "", beside, others)


def _answer(task: Path) -> list[dict[str, Any]]:
    return [{"path": one.name, "size": len(one.text.encode()) if one.text is not None else (task / "solution" / (one.beside or "")).stat().st_size, "text": one.text}
            for one in answers(task)]


def _said(text: str | None) -> str:
    """The words of an answer without the JSON around a single one, to tell a copy of it."""
    try:
        value = json.loads(text or "")
    except ValueError:
        return (text or "").strip()
    if isinstance(value, dict) and set(value) == {"response", "tools"} and isinstance(value["response"], str):  # What a reference solution writes in place of a reply.
        return value["response"].strip()
    return next(iter(value.values())).strip() if isinstance(value, dict) and len(value) == 1 and isinstance(next(iter(value.values())), str) else (text or "").strip()


def read_task(task: Path) -> dict[str, Any]:
    about = _toml(task / "task.toml").get("metadata")
    about = about if isinstance(about, dict) else {}
    given, answer = _files(task / "environment"), _answer(task)
    given = [one for one in given if one["path"] != "se-environment.json"]
    expectation = about.get("review_expectation")
    delivery = {}
    if isinstance(expectation, str) and expectation.strip():
        delivery["delivery"] = {"expectation": expectation, "has_reference": bool(answer),
                                "mode": about.get("evaluation_mode", "scored"), "files": about.get("deliverables", [])}
    if not answer and delivery:
        text = _("Expected outcome (no unique answer)") + "\n\n" + expectation
        answer = [{"path": _("Expected outcome.md"), "size": len(text.encode()), "text": text}]
    shown = {_said(one["text"]) for one in (*given, *answer)}
    return {
        **delivery,
        "id": task.name, "prompt": (_text(task / "instruction.md") or "").strip(), "given": given, "answer": answer,
        **{name: about[key] if isinstance(about.get(key), str) else "" for name, key in (("title", "title"), ("summary", "summary"), ("criteria", "scoring_criteria"))},
        "rubric": [one for one in _files(task / "tests", PROSE) if one["text"] and _said(one["text"]) not in shown],
    }


def read_draft(directory: Path) -> dict[str, Any]:
    """The benchmark in this directory as it is now: every direct subdirectory that is a task."""
    about = _toml(directory / "benchmark.toml")
    title = next((about[key] for key in ("title_zh", "title", "title_en") if isinstance(about.get(key), str)), directory.name)
    tasks = sorted(path for path in directory.iterdir() if (path / "task.toml").is_file() and not path.is_symlink())
    return {"title": title, "tasks": [read_task(task) for task in tasks[:TASKS]]}

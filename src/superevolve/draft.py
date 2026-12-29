"""What a benchmark being written says, read from its directory for the page beside the conversation:
for each task what the agent is asked, what it is given, the answer the reference solution hands in and
how it is graded. Only the text a person reviews is taken, never the scripts that grade it."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Any

from .i18n import _

TASKS = 200
FILES = 40
TEXT_BYTES = 200_000
# `cat > /app/reply.md <<'END' … END` in solve.sh: the file the reference solution hands in.
HANDED_IN = re.compile(r"""^cat\s*(?:>\s*(?P<path>["']?[^\s"'<>]+["']?)\s*<<-?|<<-?)\s*(?P<quote>["']?)(?P<tag>\w+)(?P=quote)(?:\s*>\s*(?P<path2>["']?[^\s"'<>]+["']?))?\s*$\n(?P<text>.*?)^\s*(?P=tag)\s*$""", re.MULTILINE | re.DOTALL)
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


def _answer(task: Path) -> list[dict[str, Any]]:
    """The files the reference solution writes out in full, else the ones that lie beside it."""
    script = _text(task / "solution" / "solve.sh") or ""
    written = [{"path": (found["path"] or found["path2"] or "").strip("\"'").rsplit("/", 1)[-1], "size": len(found["text"].encode()), "text": found["text"]}
               for found in HANDED_IN.finditer(script)]
    return [one for one in written if one["path"]] or _files(task / "solution", (*PROSE, ".json", ".csv"))


def _said(text: str | None) -> str:
    """The words of an answer without the JSON around a single one, to tell a copy of it."""
    try:
        value = json.loads(text or "")
    except ValueError:
        return (text or "").strip()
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

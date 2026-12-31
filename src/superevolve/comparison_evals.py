"""What an evaluation left, read for a table: what each task handed in, what its judge checked and gave, and the
answer of the benchmark's own solution. Nothing is worded here that the benchmark or its judge did not write."""

from __future__ import annotations

import json
import os
import re
import shutil
import unicodedata
from pathlib import Path, PurePosixPath
from typing import Any

from .comparison_outputs import AUDIOS, IMAGES, PAGES, TABLES, VIDEOS
from .draft import _text, _toml, answers

KEPT = "artifacts/logs/artifacts/"  # Where the platform puts what a task left to be read; what task.toml lists besides lies in artifacts/.
FILES = 10  # As many files as a cell takes: a run may leave its whole working directory.
FILE_BYTES = 64 << 20
JUDGED_BYTES = 1 << 20
STEP = re.compile(r"^steps/([^/]+)/")  # A task done in steps keeps the agent, verifier and artifacts of each apart.
COLOUR = re.compile(r"\x1b\[[0-9;]*m")
RUBRIC = ("match_criteria", "criterion", "criteria", "description", "title")


def delivered(listed: list[tuple[str, int]]) -> tuple[list[tuple[str, str]], int]:
    """The files handed in, as (path in the trial, name), the one that shows most first, and how many were left out."""
    parts = [(path, (step := STEP.match(path)) and step[1] + "/" or "", STEP.sub("", path), size) for path, size in listed]
    kept = [(path, step + inner[len(KEPT):], size) for path, step, inner, size in parts if inner.startswith(KEPT)]
    filled = {step for _path, step, inner, _size in parts if inner.startswith(KEPT)}
    kept += [(path, step + inner.removeprefix("artifacts/"), size) for path, step, inner, size in parts
             if step not in filled and inner.startswith("artifacts/") and not inner.startswith("artifacts/logs/") and inner != "artifacts/manifest.json"]

    def order(name: str) -> tuple[int, int, str]:
        suffix = PurePosixPath(name).suffix.lower()
        kinds = ({**IMAGES, **VIDEOS, **AUDIOS, **PAGES}, (".md", ".txt", ".docx", ".pdf", ".pptx", ".xlsx"), (*TABLES, ".json", ".npy"))
        return next((at for at, known in enumerate(kinds) if suffix in known), len(kinds)), name.count("/"), name

    fit = [(path, name) for path, name, size in kept if name and size <= FILE_BYTES
           and not any(part in ("", "..") or part.startswith(".") for part in name.split("/")) and not re.search(r"[\x00-\x1f\\]", name)]
    chosen = sorted(fit, key=lambda one: order(one[1]))[:FILES]
    return chosen, len(kept) - len(chosen)


def wanted(listed: list[tuple[str, int]]) -> list[str]:
    """What says how the run went: the agent's words and all its judge wrote."""
    return [path for path, size in listed if (inner := STEP.sub("", path)) == "agent/trajectory.json" or
            inner.startswith("verifier/") and inner.endswith((".json", ".txt")) and size <= JUDGED_BYTES]


def _steps(task: Path | None, runs: list[dict[str, str]]) -> list[str]:
    """The steps of a task done in steps, in their order."""
    listed = _toml(task / "task.toml").get("steps") if task else None
    named = [one["name"] for one in listed if isinstance(one, dict) and isinstance(one.get("name"), str)] if isinstance(listed, list) else []
    return named or sorted({step[1] for texts in runs for path in texts if (step := STEP.match(path))})


def _of_step(texts: dict[str, str], step: str) -> dict[str, str]:
    start = f"steps/{step}/"
    return {path[len(start):]: text for path, text in texts.items() if path.startswith(start)}


def _together(parts: list[tuple[str, str]]) -> str:
    return "\n\n".join(f"## {name}\n\n{text}" for name, text in parts if text)


def _json(text: str | None) -> Any:
    try:
        return json.loads(text or "")
    except ValueError:
        return None


def said(texts: dict[str, str]) -> tuple[str, str]:
    """What the agent was asked and what it answered. A judge that names the reply it read is taken at its word."""
    if steps := _steps(None, [texts]):
        each = [(step, *said(_of_step(texts, step))) for step in steps]
        return _together([(step, asked) for step, asked, _reply in each]), _together([(step, reply) for step, _asked, reply in each])
    trail = _json(texts.get("agent/trajectory.json"))
    turns = trail.get("steps") if isinstance(trail, dict) else None

    def words(source: str) -> list[str]:
        found = []
        for step in turns if isinstance(turns, list) else []:
            if isinstance(step, dict) and step.get("source") == source:
                told = step.get("message")
                parts = told if isinstance(told, list) else [{"text": told}]
                found.append("\n".join(part["text"] for part in parts if isinstance(part, dict) and isinstance(part.get("text"), str)))
        return found

    out = texts.get("verifier/test-stdout.txt", "")
    after = re.search(r"^score .*$", out, re.MULTILINE)
    if after and (start := out.find("{", after.end())) >= 0:
        try:
            graded = json.JSONDecoder().raw_decode(out[start:])[0]
        except ValueError:
            graded = None
        if isinstance(graded, dict) and isinstance(graded.get("reply"), str):
            return next(iter(words("user")), ""), graded["reply"].strip()
    return next(iter(words("user")), ""), next((text.strip() for text in reversed(words("agent")) if text.strip()), "")


def _points(value: Any) -> float | None:
    if isinstance(value, bool):
        return 100.0 if value else 0.0
    return round(value * 100, 2) if isinstance(value, (int, float)) and 0 <= value <= 1 else None


def points(rewards: Any) -> float | None:
    """The reward as 0 to 100; None for one that counts something else, which is not a share of the marks."""
    if not isinstance(rewards, dict) or not rewards:
        return None
    return _points(rewards["reward"] if "reward" in rewards else next(iter(rewards.values())) if len(rewards) == 1 else None)


Item = tuple[str, float | None, str]  # What was checked, the points for it if the judge gave any, and what it said of it.


def _why(one: dict[str, Any]) -> str:
    """Why a test failed. The message may say no more than that it did; the trace has what was found."""
    told = re.search(r"^E +(?:AssertionError: )?(.+)$", str(one.get("trace") or ""), re.MULTILINE)
    return told[1] if told and one.get("status") == "failed" else str(one.get("message") or "")


def _tests(texts: dict[str, str]) -> list[Item]:
    """The tests a script ran: a CTRF report, or the summary pytest prints with -rA."""
    for path, text in texts.items():
        report = _json(text) if path.endswith(".json") else None
        results = report.get("results") if isinstance(report, dict) else None
        listed = results.get("tests") if isinstance(results, dict) else None
        if isinstance(listed, list) and listed and all(isinstance(one, dict) and isinstance(one.get("name"), str) for one in listed):
            return [(one["name"].split("::", 1)[-1], {"passed": 100.0, "failed": 0.0}.get(str(one.get("status"))), _why(one)) for one in listed]
    for path, text in texts.items():
        if path.endswith(".txt") and (found := _pytest(COLOUR.sub("", text))):
            return found
    return []


def _pytest(out: str) -> list[Item]:
    """Each test pytest names, in the summary of -rA or as -v runs them. Without either it names only the ones that
    failed: that is no list of what is checked, which its own count of them tells."""
    def why_of(name: str, short: str) -> str:
        """The summary cuts a reason to the width of a terminal; the failure above it has all of it."""
        told = re.search(rf"^_+ {re.escape(name.replace('::', '.'))} _+$.*?^E +(.+?)$", out, re.MULTILINE | re.DOTALL)
        return told[1] if told and ("..." in short or not short) else short

    ran = sum(int(number) for line in re.findall(r"^=* ?(\d+ [a-z]+(?:, \d+ [a-z]+)*) in [\d.]+s", out, re.MULTILINE)
              for number, kind in re.findall(r"(\d+) (passed|failed|errors?)\b", line))
    listed = re.findall(r"^(PASSED|FAILED|ERROR) (\S+?\.py)::(.+?)(?: - (.*))?$", out, re.MULTILINE)
    as_run = [(state, file, name, "") for file, name, state in re.findall(r"^(\S+?\.py)::(.+?) (PASSED|FAILED|ERROR)\b", out, re.MULTILINE)]
    for found in (listed, as_run):
        if found and (not ran or len(found) == ran):
            twice = len({name for _state, _file, name, _why in found}) != len(found)
            return [(f"{PurePosixPath(file).name}::{name}" if twice else name, 100.0 if state == "PASSED" else 0.0, "" if state == "PASSED" else why_of(name, why or ""))
                    for state, file, name, why in found]
    return []


def _detailed(detail: Any, within: str = "") -> list[tuple[str, dict[str, Any]]]:
    """The criteria in the details Harbor's own grading kit writes: by reward, each of one judge, several, or a group."""
    if isinstance(detail, list):
        return [one for at, part in enumerate(detail, 1) for one in _detailed(part, f"{within}{at}/" if len(detail) > 1 else within)]
    if not isinstance(detail, dict):
        return []
    if isinstance(detail.get("components"), list):
        return [one for part in detail["components"] if isinstance(part, dict) for one in _detailed(part.get("detail"), f"{within}{part.get('name')}/")]
    listed = detail.get("criteria")
    return [(within + str(one.get("id") or one["name"]), one) for one in listed if isinstance(one, dict) and isinstance(one.get("name"), str)] if isinstance(listed, list) else []


def _kit(texts: dict[str, str]) -> list[tuple[str, dict[str, Any]]]:
    report = _json(texts.get("verifier/reward-details.json"))
    parts = list(report.items()) if isinstance(report, dict) else []
    found: dict[str, dict[str, Any]] = {}
    for name, detail in parts:
        for key, one in _detailed(detail, f"{name}/" if len(parts) > 1 else ""):
            # Two things looked for in one file go by one name: they are told apart by their order, the same in every run.
            found[key if key not in found else f"{key}#{sum(known.split('#')[0] == key for known in found) + 1}"] = one
    return list(found.items())


def _details(texts: dict[str, str]) -> list[Item]:
    return [(key, None if one.get("error") else _points(one.get("value")), str(one.get("error") or one.get("reasoning") or "")) for key, one in _kit(texts)]


def _kit_words(texts: dict[str, str], words: dict[str, str]) -> dict[str, str]:
    told = {key: str(one.get("description") or one["name"]).strip() for key, one in _kit(texts) if not one.get("negate")}
    return told | {key: words.get("negated", "{item}").format(item=str(one.get("description") or one["name"]).strip()) for key, one in _kit(texts) if one.get("negate")}


def _marks(texts: dict[str, str], rubric: dict[str, str]) -> list[Item]:
    """What a model gave for each item of the benchmark's rubric, by the item's id."""
    for path, text in texts.items():
        report = _json(text) if path.endswith(".json") else None
        for marks in (report, *report.values()) if isinstance(report, dict) else ():
            if rubric and isinstance(marks, dict) and all(_points(marks.get(key)) is not None for key in rubric):
                return [(key, _points(marks[key]) or 0.0, "") for key in rubric]
    return []


def _checks(texts: dict[str, str]) -> list[Item]:
    for path, text in texts.items():
        report = _json(text) if path.endswith(".json") else None
        listed = report.get("checks") if isinstance(report, dict) else None
        found = [(one["message"], _points(bool(one["passed"])) or 0.0, one["message"]) for one in listed or []
                 if isinstance(one, dict) and isinstance(one.get("message"), str) and one["message"].strip() and "passed" in one] if isinstance(listed, list) else []
        if found:
            return found
    return [(name, 100.0 if state == "PASS" else 0.0, name) for state, name in
            re.findall(r"^(PASS|FAIL) (.+)$", texts.get("verifier/test-stdout.txt", ""), re.MULTILINE)]


def _rubric(task: Path | None) -> dict[str, str]:
    """The items a benchmark wrote down for its judge: a list in tests/, each with an id."""
    for path in sorted((task / "tests").glob("*.json")) if task else ():
        listed = _json(_text(path))
        if isinstance(listed, dict):
            listed = next((listed[key] for key in ("criteria", "rubric", "items") if isinstance(listed.get(key), list)), None)
        found = {}
        for one in listed if isinstance(listed, list) else ():
            words = next((one[key].strip() for key in RUBRIC if isinstance(one.get(key), str) and one[key].strip()), None) if isinstance(one, dict) else None
            if words and isinstance(one.get("id"), (str, int)):
                found[str(one["id"])] = words
        if found and len(found) == len(listed or ()):
            return found
    kit = {}
    for path in sorted((task / "tests").rglob("*.toml")) if task else ():
        listed = _toml(path).get("criterion")
        for one in listed if isinstance(listed, list) else ():
            if isinstance(one, dict) and isinstance(one.get("description"), str) and one["description"].strip():
                kit[f"{path.parent.name}/{one.get('id') or one.get('name') or len(kit)}"] = one["description"].strip()
    return kit


def _named_tests(task: Path | None) -> dict[str, str]:
    """What the tests say they check, by the name pytest gives them."""
    import ast
    found = {}
    for path in sorted((task / "tests").rglob("*.py")) if task else ():
        try:
            tree = ast.parse(_text(path) or "")
        except (SyntaxError, ValueError):
            continue
        for node in tree.body:
            for prefix, one in [("", node)] if not isinstance(node, ast.ClassDef) else [(node.name + "::", inner) for inner in node.body]:
                if isinstance(one, (ast.FunctionDef, ast.AsyncFunctionDef)) and (told := ast.get_docstring(one)):
                    found[prefix + one.name] = told
    return found


def hand_over(task: Path | None, texts: dict[str, dict[str, str]], into: Path) -> list[str]:
    """All there is on how a task is judged, as it was written, for whoever reads what is not understood here: the
    judge, the benchmark's own solution, and what the judge wrote of each run. The names of the folders filled."""
    for part in ("tests", "solution", "steps"):
        for path in sorted((task / part).rglob("*")) if task else ():
            if path.is_file() and not path.is_symlink() and path.stat().st_size <= FILE_BYTES:
                place = into / part / path.relative_to(task / part)
                place.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                shutil.copyfile(path, place)
    for side, written in texts.items():
        for name, text in written.items():
            if ".." not in name.split("/") and not name.startswith("/"):
                place = into / side / name
                place.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                place.write_text(text, encoding="utf-8")
    return sorted(path.name for path in into.iterdir()) if into.is_dir() else []


def _shared(messages: list[str]) -> str:
    """What the same check says of every run: "Length within range, 758 words" and "…, 812 words" are one check."""
    if len(set(messages)) == 1:
        return messages[0]
    same = os.path.commonprefix(messages)
    ends = [at for at, char in enumerate(same) if unicodedata.category(char)[0] == "P"]
    return same[:ends[-1]].strip() if ends else ""


def _judged(task: Path | None, runs: list[tuple[dict[str, str], float | None]], words: dict[str, str]) -> tuple[list[str], list[list[dict] | None]]:
    """What the benchmark's judge checks, and what it gave each run for each. A run it judged by other items has none."""
    rubric = _rubric(task)
    for read in (_details, _tests, lambda texts: _marks(texts, rubric), _checks):
        every = [read(texts) if texts else [] for texts, _score in runs]
        first = next((items for items in every if items), None)
        if first is None:
            continue
        if read is _checks:
            alike = [items for items in every if len(items) == len(first)]
            names = [_shared([items[at][0] for items in alike]) for at in range(len(first))]
            if not all(names):
                continue
            held = [items if len(items) == len(first) else [] for items in every]
        else:
            order = [name for name, _points, _why in first]
            if len(set(order)) != len(order):
                continue
            told = _named_tests(task) if read is _tests else {key: word for texts, _score in runs for key, word in _kit_words(texts, words).items()} if read is _details else rubric
            names = [told.get(name, name) for name in order]
            by = [{item[0]: item for item in items} for items in every]
            held = [[one[name] for name in order] if set(one) == set(order) else [] for one in by]
        return names, [[{"score": score, "reason": why.strip() or words["missing" if score is None else "passed" if score == 100 else "failed" if score == 0 else "partly"]}
                        for _name, score, why in items] or None for items in held]
    # A script that gives one score and says no more has nothing a reader could follow: it is left to be put in words.
    return list(rubric.values()), [None for _ in runs]


def judged(task: Path | None, runs: list[tuple[dict[str, str], float | None]], words: dict[str, str]) -> tuple[list[str], list[list[dict] | None]]:
    steps = _steps(task, [texts for texts, _score in runs])
    if not steps:
        return _judged(task, runs, words)
    names: list[str] = []
    held: list[list[dict]] = [[] for _ in runs]
    for step in steps:
        own = task / "steps" / step if task else None
        checked, marks = _judged(own if own and (own / "tests").is_dir() else task, [(_of_step(texts, step), score) for texts, score in runs], words)
        if not checked or not any(marks):
            return [], [None for _ in runs]  # A part of what is checked, shown as all of it, would mislead.
        names += [f"{step}: {name}" for name in checked]
        for kept, one in zip(held, marks, strict=True):
            kept += one or [{"score": None, "reason": words["missing"]} for _ in checked]
    return names, [one if any(mark["score"] is not None for mark in one) else None for one in held]


def said_in(name: str, text: str) -> str | None:
    """The words of an answer that is one text: a Markdown file, or JSON around a single one. None for any other file.
    A table with a head and no rows is a form to fill in, so it says nothing."""
    value = _json(text)
    if isinstance(value, dict) and value:
        only, *rest = value.values()
        if isinstance(only, str) and all(one == [] for one in rest):
            lines = [line for line in only.strip().splitlines() if line.strip()]
            empty = len(lines) < 3 and all(re.fullmatch(r"\s*\|.*\|\s*" if not at else r"\s*\|[\s|:-]+\|\s*", line) for at, line in enumerate(lines))
            return "" if empty else only.strip()
    return text.strip() if name.lower().endswith((".md", ".markdown", ".txt")) else None


def heading(asked: str) -> str:
    """The short line of its own that a task opens with: it goes by that when it was given no title."""
    first, _, rest = asked.strip().partition("\n")
    title = first.lstrip("#").strip()
    return title if 0 < len(title) <= 40 and unicodedata.category(title[-1]) != "Po" and rest.strip() else ""


def about_task(task: Path | None) -> dict[str, str]:
    """Its title, its kind and all it says to the agent."""
    if task is None:
        return {}
    meta = _toml(task / "task.toml").get("metadata")
    meta = meta if isinstance(meta, dict) else {}
    asked = _text(task / "instruction.md") or _together([(step, (_text(task / "steps" / step / "instruction.md") or "").strip()) for step in _steps(task, [])])
    found = {"title": meta.get("title"), "type": meta.get("category"), "task": asked}
    if not found["title"] and (steps := _steps(task, [])):  # Its first line would be the name of a step.
        lines = (_text(task / "steps" / steps[0] / "instruction.md") or "").splitlines()
        found["title"] = next((line.strip("# ") for line in lines if line.strip("# ")), None)
    return {key: one.strip() for key, one in found.items() if isinstance(one, str) and one.strip()}


def solved(task: Path | None) -> list[dict[str, Any]]:
    """The files the benchmark's own solution hands in, for one whose run left none: each its text, or where it lies."""
    if task is None:
        return []
    found = []
    for step in _steps(task, []) or [""]:
        own = task / "steps" / step if step else task
        handed = answers(own)
        if step and not handed and (own / "solution").is_dir():
            return []  # What the earlier steps handed in is not where the task ends.
        for one in handed:
            name = f"{step}/{one.name}" if step else one.name
            if one.text is not None:
                found += [{"path": name, "text": one.text}] if one.text.strip() else []
            elif one.beside and (own / "solution" / one.beside).stat().st_size <= FILE_BYTES:
                found.append({"path": name, "file": str(own / "solution" / one.beside)})
    return found


__all__ = ["about_task", "delivered", "hand_over", "heading", "judged", "points", "said", "said_in", "solved", "wanted"]

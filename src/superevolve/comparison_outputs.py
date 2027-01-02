"""What a run produced: the files shown in a cell, kept beside the immutable table, and the score it was given."""

from __future__ import annotations

import hashlib
import json
import math
import mimetypes
import os
import re
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote

from .comparison_arrays import table_of
from .comparison_record import change, key_of, record
from .comparison_tasks import task_info
from .errors import invalid_input
from .i18n import _

SIDES = ("before", "after")
HEAD = 1200  # Characters of a text shown in the cell without asking for the file.
IMAGES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp",
          ".avif": "image/avif", ".bmp": "image/bmp", ".svg": "image/svg+xml"}
VIDEOS = {".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime", ".m4v": "video/mp4"}
AUDIOS = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4", ".aac": "audio/aac", ".ogg": "audio/ogg", ".oga": "audio/ogg", ".opus": "audio/ogg", ".flac": "audio/flac"}
PAGES = {".html": "text/html; charset=utf-8", ".htm": "text/html; charset=utf-8"}
TABLES = (".csv", ".tsv")
# A file is somebody's work, not a part of the page: it runs apart from it, with no access to the session.
APART = ("sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' https: data:; style-src 'unsafe-inline' https: data:; "
         "img-src https: data: blob:; font-src https: data:; media-src https: data: blob:; frame-ancestors 'self'")


def _text(path: Path) -> str | None:
    """The beginning of a text file; None for any other."""
    with path.open("rb") as file:
        data = file.read(HEAD * 4)
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")[:HEAD]
    except UnicodeDecodeError as error:
        # The last character may have been cut in the middle.
        return data[:error.start].decode("utf-8")[:HEAD] if len(data) - error.start < 4 and len(data) == HEAD * 4 else None


def kind_of(name: str, head: str | None) -> str:
    suffix = Path(name).suffix.lower()
    for kind, known in (("image", IMAGES), ("video", VIDEOS), ("audio", AUDIOS), ("html", PAGES)):
        if suffix in known:
            return kind
    if head is None:
        return "other"
    return "table" if suffix in TABLES else "text"


def media_of(name: str, kind: str) -> str:
    suffix = Path(name).suffix.lower()
    if kind in ("text", "table"):
        return "text/plain; charset=utf-8"
    return {**IMAGES, **VIDEOS, **AUDIOS, **PAGES}.get(suffix) or mimetypes.guess_type(name)[0] or "application/octet-stream"


def _keep(root: Path, source: Path) -> str:
    """Copy a file under its content's digest, once."""
    place = root / "files"
    place.mkdir(mode=0o700, parents=True, exist_ok=True)
    digest = hashlib.sha256()
    with source.open("rb") as file, tempfile.NamedTemporaryFile(dir=place, delete=False) as tmp:
        try:
            while block := file.read(1 << 20):
                digest.update(block)
                tmp.write(block)
            tmp.close()
            os.replace(tmp.name, place / digest.hexdigest())
        finally:
            Path(tmp.name).unlink(missing_ok=True)
    return digest.hexdigest()


def _checked(value: Any, base: Path, where: str) -> dict:
    """One cell as it was given, its paths resolved; nothing is copied before every cell is right."""
    judged = isinstance(value, dict) and "files" not in value and (value.get("score") is not None or value.get("note") or value.get("data"))  # Only what is said of it: the cell keeps the words it has.
    if not isinstance(value, dict) or not (judged or isinstance(value.get("files"), list)) or set(value) - {"files", "data", "score", "scores", "note", "reply"}:
        raise invalid_input(_("{cell}: expected files, with an optional data, score, scores, note and reply").format(cell=where))
    score = value.get("score")
    if score is not None and (isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score) or not 0 <= score <= 100):
        raise invalid_input(_("{cell}: the score goes from 0 to 100").format(cell=where))
    if any(not isinstance(value.get(key, ""), str) for key in ("note", "reply")):
        raise invalid_input(_("{cell}: note and reply must be text").format(cell=where))
    if "data" in value:
        _measured(value["data"], where)
    files, names = [], set()
    for one in value.get("files", []):
        given = {"path": one} if isinstance(one, str) else one
        if not isinstance(given, dict) or not isinstance(given.get("path"), str) or not given["path"]:
            raise invalid_input(_("{cell}: each file is a path, or an object with path and name").format(cell=where))
        path = base / Path(given["path"]).expanduser()
        name = given.get("name", path.name)
        if not isinstance(name, str) or not name or name.startswith("/") or ".." in name.split("/") or name in names or re.search(r"[\x00-\x1f\\]", name):
            raise invalid_input(_("{cell}: file names must be different and relative").format(cell=where))
        if not path.is_file():
            raise invalid_input(_("{cell}: no such file: {path}").format(cell=where, path=given["path"]))
        names.add(name)
        files.append((name, path))
    return {**({} if judged else {"files": files}), **{key: value[key] for key in ("data", "score", "scores", "note", "reply") if value.get(key) is not None}}


def _measured(value: Any, where: str) -> None:
    """What was measured of an answer, each with the same of what it is compared with when the two were measured together."""
    def number(one: Any) -> bool:
        return isinstance(one, (int, float)) and not isinstance(one, bool) and math.isfinite(one)
    right = isinstance(value, list) and value and all(
        isinstance(one, dict) and not set(one) - {"name", "value", "was", "unit"} and isinstance(one.get("name"), str) and one["name"].strip() and number(one.get("value"))
        and number(one.get("was", 0)) and isinstance(one.get("unit", ""), str) for one in value)
    if not right or len({one["name"] for one in value}) != len(value):
        raise invalid_input(_("{cell}: data is a list of measurements, each with its own name and a value, and an optional was and unit").format(cell=where))


def _standard(value: Any, where: str) -> dict:
    """The answer the benchmark comes with. It is what a right run leaves, so it has no score."""
    told = value if isinstance(value, dict) else {}
    if not (told.get("files") or told.get("reply") or told.get("data")):
        raise invalid_input(_("{cell}: a standard answer needs files, a reply or data").format(cell=where))
    return {**({"files": []} if told.get("files") or told.get("reply") else {}), **{key: one for key, one in told.items() if key not in ("score", "scores")}}


def _criteria(value: Any, where: str) -> list[str]:
    """What the benchmark's own judge checks, one text for each thing it gives points for."""
    if not isinstance(value, list) or not value or not all(isinstance(one, str) and one.strip() for one in value):
        raise invalid_input(_("{cell}: criteria is a list of texts").format(cell=where))
    return [one.strip() for one in value]


def _scores(value: Any, criteria: list[str], where: str) -> list[dict]:
    """What the judge gave for each criterion, in the same order."""
    right = isinstance(value, list) and len(value) == len(criteria) and all(
        isinstance(one, dict) and set(one) == {"score", "reason"} and isinstance(one["reason"], str) and one["reason"].strip()
        and (one["score"] is None or not isinstance(one["score"], bool) and isinstance(one["score"], (int, float)) and math.isfinite(one["score"]) and 0 <= one["score"] <= 100) for one in value)
    if not right:
        raise invalid_input(_("{cell}: scores needs a score from 0 to 100, or null where the judge left none, and a reason for each of the row's {count} criteria").format(cell=where, count=len(criteria)))
    return value


def _number(row: dict, rows: list[dict], cases: list | None) -> int:
    number = row.get("row")
    if "case" in row and "row" not in row:
        if row["case"] not in (cases or []):
            raise invalid_input(_("No row has the case {case}").format(case=row["case"]))
        return cases.index(row["case"]) + 1
    if isinstance(number, bool) or not isinstance(number, int) or not 1 <= number <= len(rows):
        raise invalid_input(_("Give the row, from 1 to {count}, or its case").format(count=len(rows)))
    return number


def attach_files(root: Path, view: str, given: Any, base: Path) -> None:
    """Put files in the cells of a saved table. The first file of a cell is what it shows; a cell given again is replaced."""
    from .comparison import BLANK, read
    page = read(root, view)
    if page is None:
        raise invalid_input(_("No saved comparisons for this task"))
    data = json.loads(page)
    if not isinstance(given, dict) or not isinstance(given.get("rows", []), list) or not (given.get("rows") or given.get("runs") or given.get(BECAUSE)):
        raise invalid_input(_("Expected a JSON object with a non-empty rows array"))
    names = _named(given.get("runs", []), data)
    reasons = {"*": _because(given[BECAUSE], BECAUSE)} if BECAUSE in given else {}
    cells: dict[str, dict] = {}
    asked: dict[str, dict] = {}
    judged = _questions(root, view, CRITERIA)
    criteria: dict[str, list[str]] = {}
    for row in given.get("rows", []):
        if not isinstance(row, dict) or not any(key in row for key in (*SIDES, STANDARD, CRITERIA, BECAUSE, *ASKED)):
            raise invalid_input(_("Each row needs standard, criteria, before, after, task, type or because"))
        number = _number(row, data["rows"], data.get("case_ids"))
        if any(key in row for key in ASKED):
            asked[_case(data, number)] = _question(row, base, str(number))
        case = _case(data, number)
        if BECAUSE in row:
            reasons[case] = _because(row[BECAUSE], f"{number}.{BECAUSE}")
        if CRITERIA in row:
            criteria[case] = _criteria(row[CRITERIA], str(number))
        for side in (*SIDES, STANDARD):
            if side in row:
                if side == STANDARD:
                    row = {**row, side: _standard(row[side], f"{number}.{side}")}
                key = f"{number}.{side}"
                if key in cells:
                    raise invalid_input(_("{cell} is given twice").format(cell=key))
                cells[key] = _checked(row[side], base, key)
                if side in SIDES and "files" in cells[key] and data["rows"][number - 1][side] == BLANK:
                    cells[key].setdefault("reply", "")
                if "scores" in cells[key]:
                    _scores(cells[key]["scores"], criteria.get(case) or judged.get(case) or [], key)
    kept = {}
    for key, cell in cells.items():
        files = []
        for name, path in cell.get("files", []):
            head = table_of(path)
            kind = "array" if head else kind_of(name, head := _text(path))
            files.append({"name": name, "size": path.stat().st_size, "sha256": _keep(root, path), "kind": kind,
                          **({"head": head} if kind in ("text", "table", "array") else {})})
        kept[key] = {**cell, "files": files} if "files" in cell else cell

    def put(found: dict) -> None:
        if names:
            runs = found.setdefault("runs", {})
            for name, told in names.items():
                runs[name] = {**told, **{key: one for key, one in runs.get(name, {}).items() if key == "cells"}}
        questions = found.setdefault("questions", {})
        for what, more in ((CRITERIA, criteria), (BECAUSE, reasons)):
            for case, value in more.items():
                if case == "*":
                    found[what] = value
                else:
                    questions.setdefault(case, {})[what] = value
        for case, shown in asked.items():
            kept_too = {key: one for key, one in questions.get(case, {}).items() if key not in ASKED}
            questions[case] = {**kept_too, **shown}
        for key, cell in kept.items():
            _put(found, root, view, data, key, cell)
    change(root, key_of(root, view), put)


def derive(root: Path, view: str, rows: list[dict]) -> list[dict]:
    """Rows read from an evaluation, without what somebody wrote over what was read before: a standard answer, or
    criteria in words of their own, which the scores for the ones read do not go with. Nor are the scores somebody
    gave the items of the same run lost."""
    from .comparison import read
    data = json.loads(read(root, view) or "{}")
    kept, before = {what: _questions(root, view, what) for what in (STANDARD, CRITERIA)}, _questions(root, view, "derived")
    cells = outputs(root, view, data)
    now: dict[str, dict] = {}
    found = []
    for row in rows:
        case = _case(data, number := _number(row, data["rows"], data.get("case_ids")))
        mine = before.get(case, {})
        now[case] = {what: row[what] for what in (CRITERIA,) if what in row}
        if CRITERIA in row and case in kept[CRITERIA] and kept[CRITERIA][case] not in (mine.get(CRITERIA), row[CRITERIA]):
            row = {key: {k: v for k, v in one.items() if k != "scores"} if key in SIDES else one for key, one in row.items() if key != CRITERIA}
            now[case] = mine
        if STANDARD in row and case in kept[STANDARD]:
            row = {key: one for key, one in row.items() if key != STANDARD}
        for side in SIDES:
            old, new, items = cells.get(f"{number}.{side}", {}), row.get(side, {}), row.get(CRITERIA) or kept[CRITERIA].get(case, [])
            if "scores" in old and "scores" not in new and new.get("score") == old.get("score") and len(old["scores"]) == len(items):
                row = {**row, side: {**new, "scores": old["scores"]}}
        found.append(row)

    def put(told: dict) -> None:
        questions = told.setdefault("questions", {})
        for case, one in now.items():
            questions.setdefault(case, {})["derived"] = one
    change(root, key_of(root, view), put)
    return found


ASKED = ("name", "task", "type")
STANDARD = "standard"  # The answer the benchmark itself comes with. It belongs to the question, not to a run.
MAKE = ("prompt", "model", "harness")  # What produced a column: what was added to the agent, its model, the agent itself.
BECAUSE = "because"  # Why what does not hold together is right as it is: said once for the table, or for one question.
REQUIRED = ("task", "make", "answer", "check")  # The whole question, the same head, what was answered wherever there are points, and nothing that contradicts itself.
OPTIONAL = (STANDARD, "criteria", "score", "scores")  # What not every benchmark comes with: left empty when the source has none.
CRITERIA = "criteria"  # And what its judge checks: the items of a test script, or a rubric.


def _because(value: Any, where: str) -> dict[str, str]:
    if not isinstance(value, dict) or not value or set(value) != {"check"} or any(not isinstance(one, str) or not one.strip() for one in value.values()):
        raise invalid_input(_("{cell}: write why under check").format(cell=where))
    return {key: one.strip() for key, one in value.items()}


def _case(data: dict, number: int) -> str:
    return data["case_ids"][number - 1] if data.get("case_ids") else f"#{number}"


def _questions(root: Path, view: str, what: str) -> dict[str, Any]:
    """One thing kept of the questions, by case. The tables of a task share them."""
    return {case: one[what] for case, one in record(root, key_of(root, view)).get("questions", {}).items() if what in one}


def _asked(root: Path, view: str) -> dict[str, dict]:
    return {case: shown for case, one in record(root, key_of(root, view)).get("questions", {}).items() if (shown := {key: one[key] for key in ASKED if key in one})}


def _runs(root: Path, view: str) -> dict[str, dict]:
    """What the runs are called and what produced them."""
    return {name: one for name, one in record(root, key_of(root, view)).get("runs", {}).items() if "name" in one}


def _reasons(root: Path, view: str) -> dict[str, dict]:
    whole = record(root, key_of(root, view)).get(BECAUSE)
    return {**({"*": whole} if whole else {}), **_questions(root, view, BECAUSE)}


def _named(runs: Any, data: dict) -> dict[str, dict]:
    known, found = [run["id"] for run in data.get("runs", [])], {}
    if not isinstance(runs, list):
        raise invalid_input(_("Each run needs its id in this table, a name and what it is"))
    for run in runs:
        if (not isinstance(run, dict) or set(run) - {"make"} != {"id", "name", "about"} or run["id"] not in known
                or not all(isinstance(run[key], str) and run[key].strip() for key in ("name", "about"))):
            raise invalid_input(_("Each run needs its id in this table, a name and what it is"))
        make = run.get("make")
        if "make" in run and (not isinstance(make, dict) or not make or set(make) - set(MAKE) or any(not isinstance(one, str) or not one.strip() for one in make.values())):
            raise invalid_input(_("A run's make is any of prompt, model and harness, each by its name"))
        found[run["id"]] = {"name": run["name"].strip(), "about": run["about"].strip(), **({"make": {key: one.strip() for key, one in make.items()}} if make else {})}
    return found


def _question(row: dict, base: Path, where: str) -> dict:
    """The words a question is shown with. The task itself may be long, so it is read from a file."""
    if any(not isinstance(row[key], str) or not row[key].strip() for key in ASKED if key in row):
        raise invalid_input(_("{cell}: task and type must be text").format(cell=where))
    shown = {key: row[key].strip() for key in ("name", "type") if key in row}
    if "task" in row:
        try:
            shown["task"] = (base / Path(row["task"]).expanduser()).read_text(encoding="utf-8").strip()
        except (OSError, UnicodeError) as error:
            raise invalid_input(_("{cell}: no such file: {path}").format(cell=where, path=row["task"])) from error
    return shown


def columns_of(root: Path, view: str, data: dict) -> dict:
    """The table's columns under the names its runs were given, with what each run is."""
    named = _runs(root, view) if data.get("runs") else {}
    told = [named.get(run["id"]) for run in data["runs"]] if named else []
    if not any(told):
        return {}
    return {"columns": [data["columns"][0], *(one["name"] if one else column for one, column in zip(told, data["columns"][1:], strict=True))],
            "about": [one["about"] if one else None for one in told],
            **({"makes": [(one or {}).get("make") for one in told]} if any("make" in (one or {}) for one in told) else {})}


def _run(root: Path, view: str, data: dict, side: str) -> str | None:
    """The run whose cells a column shows. What a run left belongs to the run: every table that shows it has them."""
    runs = data.get("runs")
    return runs[SIDES.index(side)]["id"] if runs and data.get("case_ids") and task_info(root, view).get("task_id") else None


def _put(found: dict, root: Path, view: str, data: dict, cell: str, value: dict) -> None:
    number, side = cell.split(".")
    case = _case(data, int(number))
    if side == STANDARD:
        cells, at = found["questions"].setdefault(case, {}), STANDARD
    elif run := _run(root, view, data, side):
        cells, at = found.setdefault("runs", {}).setdefault(run, {}).setdefault("cells", {}), case
    else:
        cells, at = found.setdefault("cells", {}).setdefault(view, {}), cell
    # Only said or measured of what is there: that stays. The points of an earlier score go with it.
    had = {} if "files" in value else {key: one for key, one in cells.get(at, {}).items() if key not in ("scores", "note") or "score" not in value}
    cells[at] = {**had, **value}


def outputs(root: Path, view: str, data: dict | None = None) -> dict[str, dict]:
    """By cell, "3.after" being the right side of the third row."""
    from .comparison import read
    if data is None:
        page = read(root, view)
        if page is None:
            return {}
        data = json.loads(page)
    kept, found = record(root, key_of(root, view)), {}
    if not kept:
        return {}
    for side in (*SIDES, STANDARD):
        run = None if side == STANDARD else _run(root, view, data, side)
        if side == STANDARD:
            listed = _questions(root, view, STANDARD)
        else:
            listed = kept.get("runs", {}).get(run, {}).get("cells", {}) if run else kept.get("cells", {}).get(view, {})
        for number in range(1, len(data["rows"]) + 1) if listed else ():
            cell = f"{number}.{side}"
            if one := listed.get(_case(data, number) if run or side == STANDARD else cell):
                found[cell] = one
    return found


def not_run(one: dict) -> bool:
    """Nothing was left and nothing is said about it: this run has yet to happen."""
    return one.get("files") == [] and not any(one.get(key) not in (None, "") for key in ("data", "score", "note", "reply"))


NAMED = 10  # As many cells as are named for each thing that is missing; the counts are of all of them.


def count(root: Path, view: str, rows: int) -> dict:
    """What the table has and, cell by cell, what it still lacks."""
    from .comparison import read
    data = json.loads(read(root, view) or '{"rows": []}')
    every, listed = outputs(root, view, data), _questions(root, view, CRITERIA)
    lacks: dict[str, list[str]] = {"standard": [], "criteria": [], "score": [], "item_scores": []}
    found = {}
    for number in range(1, rows + 1):
        case = _case(data, number)
        if f"{number}.{STANDARD}" not in every:
            lacks["standard"].append(case)
        if case not in listed:
            lacks["criteria"].append(case)
        for side in SIDES:
            one = found[number, side] = every.get(f"{number}.{side}", {})
            if one and not_run(one):
                continue
            if one.get("score") is None:
                lacks["score"].append(f"{case}.{side}")
            elif "scores" not in one:
                lacks["item_scores"].append(f"{case}.{side}")
    pending = sum(bool(one) and not_run(one) for one in found.values())
    return {"cells": rows * 2, "with_files": sum(bool(one.get("files")) for one in found.values()),
            "not_kept": sum(one.get("files") == [] for one in found.values()) - pending, "not_run": pending,
            "without": {what: {"count": len(cells), "first": cells[:NAMED]} for what, cells in lacks.items() if cells}}


def with_outputs(root: Path, view: str, data: dict) -> list[dict]:
    rows, found = data["rows"], outputs(root, view, data)
    asked, judged = _asked(root, view), _questions(root, view, CRITERIA)
    if not found and not asked and not judged:
        return rows
    shown = []
    for number, row in enumerate(rows, 1):
        more = dict(asked.get(_case(data, number), {}))
        if criteria := judged.get(_case(data, number)):
            more[CRITERIA] = criteria
        for side in (*SIDES, STANDARD):
            if one := found.get(f"{number}.{side}"):
                more[side + "_output"] = one if "files" not in one else {**one, "files": [
                    {**{k: file[k] for k in ("name", "size", "kind", "head") if k in file}, "url": f"/api/comparison/files/{view}/{number}/{side}/{quote(file['name'])}"}
                    for file in one["files"]]}
        shown.append({**row, **more})
    return shown


def find(root: Path, path: str, fetch: Callable[[str], bool] = lambda _sha: False) -> tuple[Path, dict, list[dict]] | None:
    """The file a page asked for by table, cell and name: only what was put there can be had. `fetch` has a file here that is not yet."""
    parts = path.split("/", 3)
    if len(parts) != 4 or not re.fullmatch(r"[1-9][0-9]*", parts[1]) or parts[2] not in (*SIDES, STANDARD):
        return None
    view, number, side, name = parts
    files = outputs(root, view).get(f"{number}.{side}", {}).get("files", [])
    for file in files:
        if file["name"] == unquote(name) and re.fullmatch("[a-f0-9]{64}", file["sha256"]):
            place = root / "files" / file["sha256"]
            for one in files if file["kind"] == "html" else [file]:  # A page is shown with what belongs to it.
                if not (root / "files" / one["sha256"]).is_file():
                    fetch(one["sha256"])
            return (place, file, files) if place.is_file() and not place.is_symlink() else None
    return None


def page_of(root: Path, file: dict, files: list[dict]) -> bytes:
    """A web page with the images, styles and scripts of the same cell written into it: set apart, it could not ask for them."""
    import base64
    text = (root / "files" / file["sha256"]).read_text(encoding="utf-8", errors="replace")
    there = {one["name"]: one for one in files}

    def inline(match: re.Match) -> str:
        written = unquote(re.sub(r"[?#].*$", "", match[3]))
        name = os.path.normpath(os.path.join(os.path.dirname(file["name"]), written))
        one = there.get(name)
        if one is None or re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:|/", written) or not (root / "files" / one["sha256"]).is_file():
            return match[0]
        media = mimetypes.guess_type(name)[0] or "application/octet-stream"
        data = base64.b64encode((root / "files" / one["sha256"]).read_bytes()).decode()
        return f"{match[1]}{match[2]}data:{media};base64,{data}{match[2]}"
    return re.sub(r"""(\s(?:src|href|poster)\s*=\s*)(["'])([^"'<>]+)\2""", inline, text).encode()


def part_of(asked: str | None, size: int) -> tuple[int, int] | None:
    """The first and last byte of a single range; a player asks for them to seek in a video or a recording."""
    found = re.fullmatch(r"bytes=(\d*)-(\d*)", asked or "")
    if not found or not (found[1] or found[2]):
        return None
    first = int(found[1]) if found[1] else max(0, size - int(found[2]))
    last = min(int(found[2]), size - 1) if found[1] and found[2] else size - 1
    return (first, last) if first <= last else None


def pour(source: Path, out: Any, first: int, last: int) -> None:
    with source.open("rb") as file:
        file.seek(first)
        left = last - first + 1
        while left and (block := file.read(min(left, 1 << 20))):
            out.write(block)
            left -= len(block)


__all__ = ["APART", "attach_files", "columns_of", "count", "derive", "find", "media_of", "outputs", "page_of", "part_of", "pour", "with_outputs"]

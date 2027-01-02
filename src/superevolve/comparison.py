"""Validate and snapshot local results. The standalone EvalResult component renders them."""

import copy
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

from .comparison_outputs import columns_of, with_outputs
from .comparison_ratings import rated
from .comparison_record import record
from .comparison_runs import check_reuse, clashes, indexed, provenance, summary
from .comparison_tasks import case_keys, index_tables, task_info
from .config import CONFIG_FILE
from .errors import CliError, invalid_input
from .i18n import _

BLANK = "—"  # Stands for no words in a cell: its files, or that there are none, are shown in their place.


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def snapshot(value: object) -> tuple[str, int]:
    if not isinstance(value, dict) or not isinstance(value.get("rows"), list) or not value["rows"]:
        raise invalid_input(_("Expected a JSON object with a non-empty rows array"))
    title = value.get("title", _("Local comparison"))
    columns = value.get("columns", [_("Original"), _("Before"), _("After")])
    if not _text(title) or not isinstance(columns, list) or len(columns) != 3 or not all(map(_text, columns)):
        raise invalid_input(_("Use a text title and three non-empty strings for columns"))
    rows = value["rows"]
    items = []
    for number, row in enumerate(rows, 1):
        if isinstance(row, dict):
            row = {**row, **{key: BLANK for key in ("before", "after") if row.get(key) == ""}}
        if not isinstance(row, dict) or not all(_text(row.get(key)) for key in ("original", "before", "after")) or any(
            key in row and not (key == "context" and row[key] is None) and not _text(row[key]) for key in ("group", "context")
        ):
            raise invalid_input(_("Row {number} needs original, before and after as text. Optional group and context must be text too.").format(number=number))
        group = row.get("group", _("Other"))
        items.append({"original": row["original"], "before": row["before"], "after": row["after"],
                      "group": group, "context": row.get("context")})
        for key in ("before_meta", "after_meta"):
            if key not in row:
                continue
            meta = row[key]
            if (not isinstance(meta, dict) or not _text(meta.get("description"))
                    or not isinstance(meta.get("tags", []), list) or not all(map(_text, meta.get("tags", [])))):
                raise invalid_input(_("Row {number}: {key} needs a description and optional tags as a list of strings").format(number=number, key=key))
            items[-1][key] = {"description": meta["description"], "tags": meta.get("tags", [])}
    page = {"title": title, "columns": columns, "rows": items}
    page.update(provenance(value, len(rows)))
    if "guidance" in value:
        if not _text(value["guidance"]):
            raise invalid_input(_("Expected guidance to be non-empty text"))
        page["guidance"] = value["guidance"]
    return json.dumps(page, ensure_ascii=False), len(rows)


def directory(home: Path) -> Path:
    """Where tables are while somebody works on them (comparison_work.py)."""
    return (home / CONFIG_FILE).parent / "tables"


def identity(page: str) -> str:
    return hashlib.sha256(page.encode()).hexdigest()


def redraft(root: Path, page: str, task: str, scope: str) -> None:
    """Set aside the drafts this table corrects. What somebody rated or built on stays, and so does a run found nowhere else."""
    data = json.loads(page)
    old = clashes({**data, "task_id": task, "scope": scope}, versions(root)) if "runs" in data else []
    runs = {run["id"] for run in data.get("runs", [])}
    if old and (rated(root, task) or record(root, task).get("plans") or any(run["id"] not in runs for view in old for run in view["runs"])):
        raise invalid_input(_("The earlier table has ratings, a workflow, or a run this one does not have, so it is not replaced. Give this run an ID of its own."))
    for view in old:
        (root / "replaced").mkdir(mode=0o700, exist_ok=True)
        os.replace(root / (view["id"] + ".json"), root / "replaced" / (view["id"] + ".json"))


def save(root: Path, page: str, *, task: str | None = None, scope: str = "main") -> None:
    """Publish complete private snapshots once, including when two panels open concurrently."""
    data = json.loads(page)
    if "runs" in data:
        check_reuse({**data, "task_id": task, "scope": scope}, versions(root))
    _publish(root, identity(page), page)


def link_records(root: Path, page: str, info: dict) -> None:
    """Index a verified legacy comparison without replacing any of its files."""
    data = json.loads(page)
    if "runs" in data or read(root, identity(page)) != page:
        raise invalid_input(_("A different record is already attached to this comparison"))
    fields = provenance(info, len(data["rows"]))
    check_reuse({**data, **fields}, versions(root))
    _publish(root / "records", identity(page), json.dumps(fields, ensure_ascii=False, sort_keys=True))


def artifacts(value: dict) -> list[dict] | None:
    """Only explicit Markdown, never file paths, remote URLs or conversation history."""
    if "artifacts" not in value:
        return None
    supplied = value["artifacts"]
    if not isinstance(supplied, list) or not supplied:
        raise invalid_input(_("Expected a non-empty list of artifacts"))
    items = []
    names = set()
    for item in supplied:
        name = item.get("name") if isinstance(item, dict) else None
        if (not _text(name) or name.strip() != name or name in names or not _text(item.get("content"))
                or not re.fullmatch(r"[\w .()·-]+", name) or name in (".", "..")):
            raise invalid_input(_("Each artifact needs a unique display name and Markdown content"))
        names.add(name)
        items.append({"name": name, "content": item["content"]})
    return items


def attach(root: Path, page: str, detail: list[dict]) -> None:
    _publish(root / "artifacts", identity(page), json.dumps(detail, ensure_ascii=False))


def with_artifacts(root: Path, page: str) -> str:
    key = identity(page)
    path = root / "artifacts" / (key + ".json")
    data = json.loads(page)
    if "runs" not in data and (links := indexed(root, key, data)):
        page = json.dumps({**data, **links}, ensure_ascii=False)
    if task := task_info(root, key):
        page = json.dumps({**json.loads(page), "title": task["title"]}, ensure_ascii=False)
    if columns := columns_of(root, key, data):
        page = json.dumps({**json.loads(page), **columns}, ensure_ascii=False)
    if (rows := with_outputs(root, key, data)) is not data["rows"]:
        page = json.dumps({**json.loads(page), "rows": rows}, ensure_ascii=False)
    if path.is_symlink() or not path.is_file():
        return page
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
        checked = artifacts({"artifacts": items})
        return json.dumps({**json.loads(page), "artifacts": checked}, ensure_ascii=False)
    except (OSError, ValueError, CliError):
        return page


def _publish(root: Path, key: str, page: str) -> None:
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    destination = root / (key + ".json")
    with tempfile.NamedTemporaryFile(dir=root, mode="w", encoding="utf-8", delete=False) as tmp:
        try:
            tmp.write(page)
            tmp.close()
            os.link(tmp.name, destination)
        except FileExistsError:
            if destination.is_symlink() or destination.read_text(encoding="utf-8") != page:
                raise invalid_input(_("A different record is already attached to this comparison")) from None
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def read(root: Path, key: str) -> str | None:
    if not re.fullmatch("[a-f0-9]{64}", key):
        return None
    path = root / (key + ".json")
    try:
        if path.is_symlink() or not path.is_file():
            return None
        page = path.read_text(encoding="utf-8")
        return page if identity(page) == key else None
    except (OSError, UnicodeError):
        return None


_listed: dict[Path, tuple[tuple, dict]] = {}


def _marks(root: Path, key: str) -> tuple:
    """What a table's entry is made of, as far as telling whether any of it changed."""
    def mark(path: Path) -> tuple[int, int, int] | None:
        try:
            state = path.lstat()
        except OSError:
            return None
        return state.st_ino, state.st_mtime_ns, state.st_size
    task = task_info(root, key).get("task_id")
    return tuple(mark(root / name) for name in (
        f"{key}.json", f"review-index/{key}.json", f"skills/{key}.json", f"records/{key}.json", f"task-index/{key}.json",
        f"task-index/cases/{key}.json", f"tasks/{task}.json", f"tables/{task or key}.json"))


def versions(root: Path) -> list[dict]:
    entries = []
    for path in root.glob("*.json"):
        marks = _marks(root, path.stem)
        kept = _listed.get(path)
        if kept and kept[0] == marks:
            entries.append(copy.deepcopy(kept[1]))
            continue
        page = read(root, path.stem)
        if page is None or (root / "review-index" / path.name).is_file():
            continue  # Pairs read without their names, which earlier versions kept: they are no table of a task.
        try:
            data = json.loads(page)
            info = indexed(root, path.stem, data)
            view = {
                **summary(data, info), **related(root, path.stem), "id": path.stem, "title": data["title"],
                "columns": data["columns"], "count": len(data["rows"]), "saved": path.stat().st_mtime_ns // 1000,
                **task_info(root, path.stem), **columns_of(root, path.stem, data),
            }
            if keys := case_keys(root, view, data["rows"], info):
                view["case_keys"] = keys
            _listed[path] = (marks, copy.deepcopy(view))
            entries.append(view)
        except (OSError, ValueError, TypeError, KeyError, CliError):
            continue
    index_tables(entries)
    return sorted(entries, key=lambda entry: entry["saved"], reverse=True)


def association(skills: list[str], change: str | None) -> dict:
    if not isinstance(skills, list) or not skills or not all(
        _text(name) and re.fullmatch(r"[\w.@+-]+(?::[\w.@+-]+)?", name) for name in skills
    ) or (change is not None and not _text(change)):
        raise invalid_input(_("Provide skill names and an optional description of the change"))
    return {"skills": list(dict.fromkeys(skills)), "change": change}


def relate(root: Path, page: str, info: dict) -> None:
    # Keep the original content ID, ordering and artifacts when indexing older snapshots.
    _publish(root / "skills", identity(page), json.dumps(info, ensure_ascii=False))


def related(root: Path, key: str) -> dict:
    source = root / "skills" / (key + ".json")
    if not source.is_symlink() and source.is_file():
        try:
            info = json.loads(source.read_text(encoding="utf-8"))
            if isinstance(info, dict):
                return association(info.get("skills"), info.get("change"))
        except (OSError, ValueError, CliError):
            pass
    return {}


def load_answers(path: Path) -> dict:
    try:
        if path.is_file():
            paths = {"1": path}
        else:
            paths = {p.stem: p for p in sorted(path.glob("*.json"))}
        if not paths or any(p.is_symlink() or not p.is_file() for p in paths.values()):
            raise invalid_input(_("expected saved answers"))
        result = {key: json.loads(p.read_text(encoding="utf-8")) for key, p in paths.items()}
    except (ValueError, OSError) as error:
        raise invalid_input(str(error)) from error
    for key, row in result.items():
        if not (isinstance(row, dict) and row.get("complete") is True and row.get("stop_reason", "end_turn") == "end_turn"
                and all(isinstance(row.get(k), str) and row[k].strip() for k in ("question", "reply"))):
            raise invalid_input(_("missing or incomplete reply: {case}").format(case=key))
    return result


def pair_answers(left: Path, right: Path, title: str | None, labels: list[str] | None) -> dict:
    before, after = load_answers(left), load_answers(right)
    if before.keys() != after.keys():
        raise invalid_input(_("the two sets of case names differ"))
    rows = []
    for key, a in before.items():
        b = after[key]
        if a["question"] != b["question"]:
            raise invalid_input(_("different questions: {case}").format(case=key))
        rows.append({"original": a["question"], "before": a["reply"], "after": b["reply"], "context": key})
    return {"title": title or _("Original replies"), "rows": rows,
            "columns": [_("Question"), *(labels or [_("Before"), _("After")])]}

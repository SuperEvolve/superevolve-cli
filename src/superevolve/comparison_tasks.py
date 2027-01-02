"""Local task membership is independent of the immutable comparison and its caption."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .errors import invalid_input
from .i18n import _

SCOPES = ("main", "validation", "audit")
TASK = re.compile(r"[a-z0-9][a-z0-9_-]*")


def _load(path: Path) -> dict:
    try:
        if not path.is_symlink() and path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except (OSError, ValueError):
        pass
    return {}


def validate_task(task: str) -> None:
    if not isinstance(task, str) or not TASK.fullmatch(task):
        raise invalid_input(_("Use a task ID with lowercase letters, digits, underscores or hyphens"))


def task_info(root: Path, key: str) -> dict:
    info = _load(root / "task-index" / (key + ".json"))
    task = info.get("task_id")
    if not isinstance(task, str) or not TASK.fullmatch(task) or info.get("scope") not in SCOPES:
        return {}
    title = _load(root / "tasks" / (task + ".json")).get("title")
    if not isinstance(title, str) or not title.strip():
        return {}
    result = {"title": title, "task_id": task, "scope": info["scope"]}
    refs = info.get("references")
    if isinstance(refs, list) and len(refs) == 2 and all(isinstance(r, dict) and r.get("id") for r in refs):
        result.update(runs=refs, derived=True)
    return result


def link_task(root: Path, page: str, task: str, title: str, scope: str = "main", *, references=None) -> None:
    from .comparison import _publish, identity, read
    validate_task(task)
    key = identity(page)
    if read(root, key) != page or not isinstance(title, str) or not title.strip() or scope not in SCOPES:
        raise invalid_input(_("Invalid comparison task"))
    info = {"task_id": task, "scope": scope}
    if references is not None:
        ids, sources = references
        info["references"], keys = _verified_runs(root, task, scope, json.loads(page), ids, sources)
    old = task_info(root, key)
    if old and (old["task_id"] != task or old["scope"] != scope):
        raise invalid_input(_("A different record is already attached to this comparison"))
    _publish(root / "tasks", task, json.dumps({"title": title}, ensure_ascii=False))
    if not old or references is not None:
        _publish(root / "task-index", key, json.dumps(info, sort_keys=True))
    if references is not None:
        _publish(root / "task-index" / "cases", key, json.dumps({"keys": keys}))


def task_views(history: list[dict], task: str) -> list[dict]:
    validate_task(task)
    views = [v for v in history if v.get("task_id") == task]
    return sorted(views, key=lambda v: (SCOPES.index(v["scope"])))


def _verified_runs(root: Path, task: str, scope: str, data: dict, ids: list[str], sources: list) -> tuple[list[dict], list[str]]:
    """A curated view can reorder or annotate cases without producing any new answers."""
    from .comparison import read, versions
    from .comparison_runs import indexed, provenance
    provenance({"case_ids": ids}, len(data["rows"]))
    history = {v["id"]: v for v in task_views(versions(root), task) if v["scope"] == scope and not v.get("derived")}
    runs = []
    aligned = []
    for side, (key, idx) in zip(("before", "after"), sources, strict=True):
        view = history.get(key)
        page = read(root, key)
        if not view or not page or idx not in (0, 1) or not view.get("runs"):
            raise invalid_input(_("Invalid comparison task"))
        original = json.loads(page)
        keys = indexed(root, key, original).get("case_ids")
        source = ("before", "after")[idx]
        if not keys or set(keys) != set(ids):
            raise invalid_input(_("Invalid comparison task"))
        rows = dict(zip(keys, original["rows"], strict=True))
        by_case = dict(zip(keys, view["case_keys"], strict=True))
        aligned.append([by_case[k] for k in ids])
        for case, row in zip(ids, data["rows"], strict=True):
            if any(row.get(side + suffix) != rows[case].get(source + suffix) for suffix in ("", "_meta")):
                raise invalid_input(_("A run ID already refers to different inputs, outputs or rules"))
        runs.append(view["runs"][idx])
    if runs[0]["id"] == runs[1]["id"] or history[sources[0][0]]["inputs"] != history[sources[1][0]]["inputs"]:
        raise invalid_input(_("Invalid comparison task"))
    if aligned[0] != aligned[1]:
        raise invalid_input(_("Invalid comparison task"))
    return runs, aligned[0]


def case_keys(root: Path, view: dict, rows: list[dict], info: dict) -> list[str]:
    """Use input identity across runs. Never align by position or by output similarity."""
    from .comparison_runs import _digest
    if not view.get("task_id") or view.get("scope") == "audit":
        return []
    if view.get("derived"):
        keys = _load(root / "task-index" / "cases" / (view["id"] + ".json")).get("keys")
        if (isinstance(keys, list) and len(keys) == len(rows)
                and all(isinstance(k, str) and re.fullmatch("[0-9a-f]{64}", k) for k in keys)
                and len(set(keys)) == len(keys)):
            return keys
        # A historical presentation without verified alignment remains available in history.
        return []
    ids = info.get("case_ids")
    keys = [_digest(["id", ids[i], r["original"]] if ids else
                    ["input", r["original"], r.get("group"), r.get("context")])
            for i, r in enumerate(rows)]
    if len(set(keys)) != len(keys):
        return [_digest([view["id"], i]) for i in range(len(rows))]
    return keys


def has_table(root: Path, name: str) -> bool:
    from .comparison import versions
    return bool(TASK.fullmatch(name)) and bool(task_views(versions(root), name))


def index_tables(views: list[dict]) -> None:
    cases: dict[str, set[str]] = {}
    for view in views:
        if view.get("case_keys"):
            cases.setdefault(view["task_id"], set()).update(view["case_keys"])
    for view in views:
        if view.get("task_id") in cases:
            view["table_count"] = len(cases[view["task_id"]])

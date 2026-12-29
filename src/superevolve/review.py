"""Project two local trial directories into the existing comparison panel. Never run task code."""
from __future__ import annotations

import json
import secrets
from pathlib import Path

from .draft import _text, _toml
from .errors import invalid_input
from .i18n import _
from .static_check import delivery_errors


def _read(root: Path, *parts: str) -> str | None:
    current = root
    if root.is_symlink():
        return None
    for part in parts:
        if part in ("", ".", "..") or "/" in part or "\\" in part:
            raise invalid_input(_("Unsafe review path"))
        current = current / part
        if current.is_symlink():
            return None
    return _text(current)


def _object(root: Path, *parts: str) -> dict:
    raw = _read(root, *parts)
    if raw is None:
        path = root.joinpath(*parts)
        if path.exists() or path.is_symlink():
            raise invalid_input(_("Invalid trial metadata"))
        return {}
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise invalid_input(_("Invalid trial metadata"))
    return value


def _failure(folder: Path, mode: str) -> str | None:
    status = _object(folder, "status.json")
    if status.get("held_out") or status.get("holdout"):
        raise invalid_input(_("Held-out trials cannot be reviewed"))
    if status.get("task", folder.name) != folder.name:
        raise invalid_input(_("Task id does not match its folder"))
    error = status.get("error_type")
    if error and not (mode == "arena" and error == "RewardFileNotFoundError"):
        return _("Environment failed · no judgement") if error == "SandboxException" else _("Run failed · no judgement")
    if status.get("state", "finished") != "finished":
        return _("Run incomplete · no judgement")
    return None


def _manuscript(folder: Path, files: list[str]) -> tuple[str, bool]:
    failure = _failure(folder, "arena")
    if failure:
        return failure, False
    texts = []
    for filename in files:
        text = _read(folder, "logs", "artifacts", *filename.split("/"))
        if text is None:
            text = _read(folder, "artifacts", "logs", "artifacts", *filename.split("/"))
        if text is None:
            text = _read(folder, "artifacts", *filename.split("/"))
        if not text or not text.strip():
            return _("Work missing or unreadable"), False
        texts.append(text)
    return "\n\n".join(texts), True


def _result(folder: Path) -> tuple[dict, str | None]:
    failure = _failure(folder, "scored")
    if failure:
        return {}, failure
    report = _object(folder, "logs", "verifier", "reward_detail.json")
    if not report:
        report = _object(folder, "verifier", "reward_detail.json")
    items = report.get("items")
    if not isinstance(items, dict) or not items:
        return {}, _("No item evidence")
    return items, None if report.get("batch") is True else _("Incomplete batch or wrong order")


def _cell(item: object, issue: str | None) -> str:
    if not isinstance(item, dict):
        return issue or _("Item missing")
    title, tags, description, issues = (item.get(k) for k in ("title", "tags", "description", "issues"))
    if not (isinstance(title, str) and isinstance(description, str) and isinstance(tags, list)
            and isinstance(issues, list) and all(isinstance(v, str) for v in [*tags, *issues])):
        raise invalid_input(_("Malformed business item"))
    notes = [*issues, *([issue] if issue else [])]
    return "\n\n".join(filter(None, [
        "**" + title + "**" if title else _("Item missing"), " · ".join(tags), description,
        *("**" + _("Review") + "** " + note for note in notes),
    ]))


def review_pair(bench: Path, left: Path, right: Path, title: str | None, labels: list[str] | None) -> dict:
    if not all(d.is_dir() for d in (bench, left, right)) or left.samefile(right):
        raise invalid_input(_("Use a benchmark and two different local trial directories"))
    rows, modes = [], set()
    slots = {}
    for task in sorted(bench.iterdir()):
        if task.is_symlink() or not (task / "task.toml").is_file():
            continue
        meta = _toml(task / "task.toml").get("metadata")
        if not isinstance(meta, dict) or delivery_errors(meta):
            raise invalid_input(_("Check the task delivery metadata"))
        mode = meta.get("evaluation_mode", "scored")
        modes.add(mode)
        group = meta.get("title") or task.name
        if mode == "arena":
            files = meta.get("deliverables")
            if not files or meta.get("artifact_type") not in ("markdown", "text"):
                raise invalid_input(_("Local blind review requires declared text or Markdown works"))
            order = [0, 1]
            secrets.SystemRandom().shuffle(order)
            pair = [_manuscript((left, right)[idx] / task.name, files) for idx in order]
            if not all(ok for work, ok in pair):
                state = _("Not enough works")
            elif pair[0][0] == pair[1][0]:
                state = _("Identical works · no choice needed")
            else:
                slots[task.name] = order
                state = _("Pending preference")
            rows.append({"original": group, "context": meta.get("review_expectation") or meta.get("summary") or task.name,
                             "group": state, "before": pair[0][0], "after": pair[1][0]})
            continue
        spec = json.loads(_read(task, "tests", "review.json") or "null")
        if not isinstance(spec, list) or not spec:
            raise invalid_input(_("Scored item review requires tests/review.json"))
        pair = [_result(run / task.name) for run in (left, right)]
        seen = set()
        for item in spec:
            if not isinstance(item, dict) or not all(isinstance(item.get(k), str) and item[k].strip()
                                                    for k in ("id", "label", "expectation")) or item["id"] in seen:
                raise invalid_input(_("Invalid or duplicate review item"))
            key = item["id"]
            seen.add(key)
            a, b = (_cell(items.get(key), issue) for items, issue in pair)
            rows.append({"original": item["label"], "context": key+" · "+item["expectation"], "group": group, "before": a, "after": b})
        if any(set(items) - seen for items, problem in pair):
            raise invalid_input(_("Unexpected object in trial evidence"))
    if not rows or len(modes) != 1:
        raise invalid_input(_("Use one non-empty benchmark with a single evaluation mode"))
    if modes == {"arena"}:
        about = _toml(bench / "benchmark.toml")
        task_title = next((about[k] for k in ("title_zh", "title", "title_en")
                           if isinstance(about.get(k), str) and about[k].strip()), bench.name)
        return {"private_slots": slots, "task_title": task_title, "title": _("Blind review"), "columns": [_("Task and expectation"), "A", "B"], "rows": rows}
    return {"title": title or bench.name, "columns": [_("Task and expectation"), *(labels or [_("Before"), _("After")])], "rows": rows}

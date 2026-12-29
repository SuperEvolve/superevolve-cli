"""Associate a local view with a task without changing its content ID or blind order."""
from __future__ import annotations

import json
from pathlib import Path

from .errors import invalid_input
from .i18n import _


def _load(path: Path) -> dict:
    try:
        if not path.is_symlink() and path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except (OSError, ValueError):
        pass
    return {}


def _pair(info: dict, slots: dict, length: int) -> bool:
    ids, names = info.get("tasks"), info.get("labels")
    return (isinstance(names, list) and len(names) == 2 and all(isinstance(n, str) and n.strip() for n in names)
            and names[0] != names[1] and isinstance(ids, list) and len(ids) == length
            and all(isinstance(k, str) and slots.get(k) in ([0, 1], [1, 0]) for k in ids)
            and len(set(ids)) == length)


def _valid(info: dict) -> bool:
    return (isinstance(info.get("title"), str) and bool(info["title"].strip())
            and info.get("section") in ("blind", "check", "failed"))


def link_review(root: Path, page: str, title: str, section: str, *, tasks=None, labels=None) -> None:
    from .comparison import _publish, identity, read
    key = identity(page)
    info = {"title": title, "section": section}
    if read(root, key) != page or not _valid(info):
        raise invalid_input(_("Invalid review index"))
    if labels is not None:
        info.update(tasks=tasks, labels=labels)
        slots = _load(root / "private-slots" / (key + ".json"))
        if section != "blind" or not _pair(info, slots, len(json.loads(page)["rows"])):
            raise invalid_input(_("Invalid review index"))
    _publish(root / "review-index", key, json.dumps(info, ensure_ascii=False, sort_keys=True))


def review_info(root: Path, key: str, count: int) -> dict:
    info = _load(root / "review-index" / (key + ".json"))
    if not _valid(info):
        return {}
    slots = _load(root / "private-slots" / (key + ".json"))
    return {"title": info["title"], "section": info["section"],
            "canIdentify": info["section"] == "blind" and _pair(info, slots, count)}


def identified(root: Path, page: str) -> str | None:
    """Return consistently aligned columns only for an explicit, local source request."""
    from .comparison import identity
    key = identity(page)
    data = json.loads(page)
    info = _load(root / "review-index" / (key + ".json"))
    slots = _load(root / "private-slots" / (key + ".json"))
    if not _valid(info) or info["section"] != "blind" or not _pair(info, slots, len(data["rows"])):
        return None
    for row, task in zip(data["rows"], info["tasks"], strict=True):
        if slots[task] == [1, 0]:
            row["before"], row["after"] = row["after"], row["before"]
    data.update(title=info["title"], columns=[data["columns"][0], *info["labels"]])
    return json.dumps(data, ensure_ascii=False)

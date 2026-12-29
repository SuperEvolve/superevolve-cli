"""What the person thinks of each reply in a saved comparison. Kept beside the archive, which stays as it was.

A rating belongs to the reply itself, so the same reply shows it in every comparison of its task."""
import hashlib
import json
import os
import re
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from .comparison_tasks import task_info

VALUES = ("good", "fair", "bad")


def _reply(root: Path, view: str, row: dict, side: str) -> dict:
    meta = row.get(side + "_meta") or {}
    return {"task_id": task_info(root, view).get("task_id"), "original": row["original"], "reply": row[side],
            "description": meta.get("description"), "tags": meta.get("tags", [])}


def _key(reply: dict) -> str:
    return hashlib.sha256(json.dumps(reply, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _kept(root: Path, reply: dict) -> dict:
    """The rating with its time; a value of None is one taken back."""
    path = root / "ratings" / (_key(reply) + ".json")
    if path.is_symlink() or not path.is_file():
        return {}
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(found, dict) or found.get("value") not in (*VALUES, None) or not isinstance(found.get("rated_at"), str):
        return {}
    reason = found.get("reason")
    return {"value": found["value"], "rated_at": found["rated_at"], **({"reason": reason} if isinstance(reason, str) and reason else {})}


def told(reason: object) -> bool:
    """What is wrong with a bad reply, in the person's words, or nothing."""
    return reason is None or isinstance(reason, str) and len(reason) <= 500


def _keep(root: Path, reply: dict, value: str | None, rated_at: str, reason: str | None = None) -> None:
    more = {"reason": reason.strip()} if value == "bad" and reason and reason.strip() else {}
    write(root / "ratings" / (_key(reply) + ".json"), {**reply, "value": value, "rated_at": rated_at, **more})


def write(path: Path, value: dict) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as tmp:
        json.dump(value, tmp, ensure_ascii=False, sort_keys=True)
    os.replace(tmp.name, path)


def _rows(root: Path, view: str) -> list[dict]:
    from .comparison import read
    page = read(root, view)
    return json.loads(page)["rows"] if page else []


def ratings(root: Path, view: str) -> dict[str, str]:
    """By cell, "3.after" being the right side of the third row."""
    return {cell: kept["value"] for cell, kept in timed(root, view).items() if kept["value"]}


def timed(root: Path, view: str) -> dict[str, dict]:
    """The same with the time of each, and the ones taken back."""
    return {f"{number}.{side}": kept for number, row in enumerate(_rows(root, view), 1) for side in ("before", "after")
            if (kept := _kept(root, _reply(root, view, row, side)))}


def merge(root: Path, task: str, content: dict, given: dict[str, dict]) -> None:
    """Take ratings made on another computer, where they are later than the ones here."""
    for cell, one in given.items():
        number, side = cell.split(".")
        row = content["rows"][int(number) - 1]
        reply = {"task_id": task, "original": row["original"], "reply": row[side]["text"],
                 "description": row[side].get("description"), "tags": row[side].get("tags", [])}
        if one["rated_at"] > _kept(root, reply).get("rated_at", ""):
            _keep(root, reply, one["value"], one["rated_at"], one.get("reason"))


def rate(root: Path, view: str, row: object, side: object, value: object, reason: object = None) -> dict[str, str] | None:
    """Set or clear one cell; None for a cell this comparison does not have."""
    rows = _rows(root, view)
    if type(row) is not int or not 1 <= row <= len(rows) or side not in ("before", "after") or value not in (*VALUES, None) or not told(reason):
        return None
    _keep(root, _reply(root, view, rows[row - 1], str(side)), value, now(), reason)  # type: ignore[arg-type]
    return ratings(root, view)


def rated(root: Path, task: str) -> list[dict]:
    """For the agent: every reply rated in this task, whichever comparison it was rated in."""
    items = []
    for path in sorted((root / "ratings").glob("*.json")):
        if path.is_symlink() or not re.fullmatch("[a-f0-9]{64}", path.stem):
            continue
        try:
            item = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(item, dict) and item.get("task_id") == task and item.get("value") in VALUES:
            items.append({"rating": item["value"], **{k: item[k] for k in ("original", "reply", "description", "tags", "reason") if item.get(k)}})
    return sorted(items, key=lambda item: (item["original"], item["reply"]))

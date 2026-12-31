"""What the person thinks of each reply in a saved comparison. Kept beside the archive, which stays as it was.

A rating belongs to the reply itself, so the same reply shows it in every comparison of its task."""
import contextlib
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


SHOWN = 2_000  # Characters of a long reply that name it, with a digest of all of it: a rating need not carry all of it.


def short(text: str) -> str:
    """The console names a reply the same way (super-evolve/web/src/lib/rated-table.ts), so a rating given there is found here."""
    return f"{text[:SHOWN]}\u2026 {hashlib.sha256(text.encode()).hexdigest()[:16]}" if len(text) > SHOWN else text


def replies(root: Path, view: str) -> list[dict]:
    """The rows with what each cell holds in words, as ratings know them."""
    from .comparison import BLANK, read
    from .comparison_outputs import outputs
    page = read(root, view)
    data = json.loads(page) if page else {"rows": []}
    left = outputs(root, view, data) if any(BLANK in (row["before"], row["after"]) for row in data["rows"]) else {}

    def own(number: int, row: dict, side: str) -> str:
        """The reply of a cell. One without words in the table is told from the others by what its run left."""
        kept = left.get(f"{number}.{side}", {})
        return row[side] if row[side] != BLANK else short(kept.get("reply") or " ".join(f"{one['name']}:{one['sha256'][:16]}" for one in kept.get("files", [])) or BLANK)
    return [{**row, **{side: own(number, row, side) for side in ("before", "after")}} for number, row in enumerate(data["rows"], 1)]


def ratings(root: Path, view: str) -> dict[str, str]:
    """By cell, "3.after" being the right side of the third row."""
    return {cell: kept["value"] for cell, kept in timed(root, view).items() if kept["value"]}


def timed(root: Path, view: str) -> dict[str, dict]:
    """The same with the time of each, and the ones taken back."""
    return {f"{number}.{side}": kept for number, row in enumerate(replies(root, view), 1) for side in ("before", "after")
            if (kept := _kept(root, _reply(root, view, row, side)))}


def entries(root: Path, task: str) -> dict[str, dict]:
    """What the workspace keeps of this task's ratings, by the digest that names each reply. The ones taken back are among them."""
    found = {}
    for path in (root / "ratings").glob("*.json"):
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
            one = json.loads(path.read_text(encoding="utf-8")) if not path.is_symlink() else {}
            reply = {name: one[name] for name in ("task_id", "original", "reply", "description", "tags")}
            if reply["task_id"] == task and _key(reply) == path.stem and (kept := _kept(root, reply)) and datetime.fromisoformat(kept["rated_at"]).tzinfo:
                found[path.stem] = {**{name: reply[name] for name in ("original", "reply", "description", "tags")}, **kept}
    return found


def take(root: Path, task: str, key: str, one: dict) -> None:
    """Keep a rating made elsewhere, unless the one here is later."""
    reply = {"task_id": task, **{name: one.get(name) for name in ("original", "reply", "description")}, "tags": one.get("tags") or []}
    if (_key(reply) == key and one.get("value") in (*VALUES, None) and isinstance(one.get("rated_at"), str)
            and one["rated_at"] >= _kept(root, reply).get("rated_at", "")):
        _keep(root, reply, one["value"], one["rated_at"], one.get("reason"))


def rate(root: Path, view: str, row: object, side: object, value: object, reason: object = None) -> dict[str, str] | None:
    """Set or clear one cell; None for a cell this comparison does not have."""
    rows = replies(root, view)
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

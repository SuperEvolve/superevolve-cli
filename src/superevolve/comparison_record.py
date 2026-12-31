"""Everything kept of a task's table beside its pages, in one file: its questions, what each run left, and its plans.

tables/<task>.json holds
  questions  by case: name, task, type, standard, criteria, because, derived
  runs       by run: name, about, make, and cells by case. Every table that shows the run has them
  cells      by table and cell, where a table names no runs
  because    why what does not hold together is right, for the whole table
  plans      each plan saved, the latest last

A table outside any task has a record under its own ID."""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import shutil
import tempfile
import threading
from collections.abc import Callable, Iterator
from pathlib import Path

from .comparison_ratings import write
from .comparison_tasks import _load, task_info

TABLES = "tables"
_changing = threading.RLock()
_seen: dict[Path, tuple[tuple[int, int, int], dict]] = {}


def key_of(root: Path, view: str) -> str:
    return task_info(root, view).get("task_id") or view


def record(root: Path, key: str) -> dict:
    """The record as it is now. It is shared: change it with change()."""
    _convert(root)
    return _read(root / TABLES / (key + ".json"))


def change(root: Path, key: str, do: Callable[[dict], None]) -> None:
    """Change a record in place, one process at a time."""
    _convert(root)
    with _alone(root):
        path = root / TABLES / (key + ".json")
        found = _load(path)
        do(found)
        write(path, found)


def _read(path: Path) -> dict:
    try:
        if path.is_symlink():
            return {}
        state = path.stat()
    except OSError:
        return {}
    mark = (state.st_ino, state.st_mtime_ns, state.st_size)
    kept = _seen.get(path)
    if not kept or kept[0] != mark:
        kept = _seen[path] = (mark, _load(path))
    return kept[1]


@contextlib.contextmanager
def _alone(root: Path) -> Iterator[None]:
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with _changing, (root / ".tables.lock").open("a") as lock:
        try:
            import fcntl
        except ImportError:  # Windows: only the threads of one process wait for each other.
            yield
            return
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def _convert(root: Path) -> None:
    """Bring the records of an archive from before into one each, once. The files they were in stay as they are."""
    if (root / TABLES).exists() or not ((root / "outputs").is_dir() or (root / "workflows").is_dir()):
        return
    with _alone(root):
        if (root / TABLES).exists():
            return
        into = Path(tempfile.mkdtemp(prefix=".tables-", dir=root))
        try:
            for key, found in _old(root).items():
                write(into / (key + ".json"), found)
            os.replace(into, root / TABLES)
        finally:
            shutil.rmtree(into, ignore_errors=True)


def _old(root: Path) -> dict[str, dict]:
    from .comparison import read
    found: dict[str, dict] = {}

    def of(key: str) -> dict:
        return found.setdefault(key, {})

    for path in sorted((root / "outputs" / "about").glob("*.json")):
        key, _dot, what = path.stem.rpartition(".")
        for name, value in _load(path).items():
            if what == "runs":
                of(key).setdefault("runs", {}).setdefault(name, {}).update(value)
            elif what == "because" and name == "*":
                of(key)["because"] = value
            else:
                more = value if what == "cases" else {what: value}
                of(key).setdefault("questions", {}).setdefault(name, {}).update(more)
    for path in (root / "outputs").glob("*.json"):
        if cells := _load(path):
            of(key_of(root, path.stem)).setdefault("cells", {})[path.stem] = cells
    # What a run left was under a digest of its task and name; the tables tell which run that is.
    for page in (*root.glob("*.json"), *(root / "replaced").glob("*.json")):
        task = task_info(root, page.stem).get("task_id")
        for run in _load(page).get("runs") or () if task else ():
            digest = hashlib.sha256(json.dumps([task, run["id"]], ensure_ascii=False).encode()).hexdigest()
            if cells := _load(root / "outputs" / "runs" / (digest + ".json")):
                of(task).setdefault("runs", {}).setdefault(run["id"], {})["cells"] = cells
    for home in (root / "workflows").glob("*"):
        if home.is_symlink() or not home.is_dir():
            continue
        for path in sorted((one for one in home.glob("*.json") if not one.is_symlink()), key=lambda one: one.stat().st_mtime_ns):
            if page := read(home, path.stem):
                of(home.name).setdefault("plans", []).append({"id": path.stem, "saved": int(path.stat().st_mtime), "plan": json.loads(page)})
    return found


__all__ = ["change", "key_of", "record"]

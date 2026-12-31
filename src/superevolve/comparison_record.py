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
    return _read(root / TABLES / (key + ".json"))


def change(root: Path, key: str, do: Callable[[dict], None]) -> None:
    """Change a record in place, one process at a time."""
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


__all__ = ["change", "key_of", "record"]

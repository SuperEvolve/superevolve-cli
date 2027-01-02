"""Tables are kept in the workspace, not on this computer. What a command or an open page works on is here while
somebody uses it, and the last one to leave takes it away.

Nothing is taken away that the workspace does not have: signed out, or without an answer from it, a table stays
until the next command that gets through. Versions up to 0.6 kept every table in `comparisons`; such a table is
copied from there the first time it is asked for, and that directory is left as it is."""
from __future__ import annotations

import contextlib
import os
import shutil
import sys
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Any

import httpx

from .comparison_files import unsent_files
from .comparison_ratings import write
from .comparison_sync import account
from .comparison_tasks import TASK, _load

BEFORE = "comparisons"
KEPT = ("drafts", "sent", "carried")  # Where a benchmark's own directory is, what a candidate was made of, and what came over from BEFORE. No table.


class Use:
    """This process works on the tables in `root`."""

    def __init__(self, root: Path) -> None:
        self.root, self.mark = root, root.with_name(root.name + ".lock")
        self.file: Any = None
        self.hold()

    def hold(self) -> None:
        if self.file or not self.root.parent.is_dir():  # Nothing is made in a home that se has nothing in.
            return
        with contextlib.suppress(OSError):  # An agent's sandbox may not let it write here: then nothing is left here either.
            if sys.platform == "win32":  # An open file cannot be removed there, so that it is there says that somebody works.
                self.mark = self.root.with_name(f"{self.root.name}.{os.getpid()}.lock")
                self.file = self.mark.open("w")
            else:
                import fcntl
                self.file = self.mark.open("w")
                fcntl.flock(self.file, fcntl.LOCK_SH)

    @contextlib.contextmanager
    def _alone(self) -> Iterator[bool]:
        """Lets go, and says whether nobody else works here. Whoever comes meanwhile waits."""
        file, self.file = self.file, None
        if file is None:
            yield False
            return
        with file:
            if sys.platform == "win32":
                file.close()
                alone = True
                for other in self.root.parent.glob(self.root.name + ".*.lock"):
                    try:
                        other.unlink(missing_ok=True)
                    except OSError:
                        alone = False
                yield alone
                return
            import fcntl
            fcntl.flock(file, fcntl.LOCK_UN)
            try:
                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                yield False
                return
            yield True

    def leave(self, whose: Callable[[], Mapping[str, str]], client: httpx.Client | None = None, later: Callable[[Mapping[str, str]], bool] | None = None) -> list[str]:
        """The tables that stay, because the workspace does not have all of them. `whose` is asked for the account only
        when there is something to send. `later` may have another process send it: it says whether one does."""
        if self.root.is_dir():
            self.hold()
        waiting = unsent(self.root)
        if waiting and (place := whose()) and (mine := self._of(waiting, place)):
            if later and later(place):
                waiting = [task for task in waiting if task not in mine]
            else:
                self.send(mine, place, client)
                waiting = unsent(self.root)
        with self._alone() as alone:
            if alone and not unsent(self.root):
                _clear(self.root)
        return waiting

    def _of(self, waiting: list[str], place: Mapping[str, str]) -> list[str]:
        """What belongs to another account is not sent to this one unasked."""
        return [task for task in waiting if _load(self.root / "synced" / (task + ".json")).get("account") in (None, account(place))]

    def send(self, waiting: list[str], place: Mapping[str, str], client: httpx.Client | None = None) -> None:
        from .comparison_store import bring_together
        for task in self._of(waiting, place):
            if not bring_together(self.root, task, place, client=client):
                return


def deliver(root: Path, place: Mapping[str, str]) -> None:
    """A process of its own sends what a command left, so that nobody waits for a large table on a slow line."""
    use = Use(root)
    with contextlib.suppress(OSError), root.with_name(root.name + ".sending").open("w") as file:
        if sys.platform != "win32":
            import fcntl
            try:
                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:  # Another one does, and looks again when it is through.
                return
        before: list[str] = []
        while (waiting := unsent(root)) and waiting != before:
            use.send(waiting, place)
            before = waiting
    use.leave(dict)


def look(root: Path, task: str, of: str) -> None:
    """This table only shows what runs of the benchmark `of` left, which the evaluation service keeps: none is made of it in the workspace."""
    write(root / "looks" / (task + ".json"), {"of": of})


def looks_at(root: Path, task: str) -> str | None:
    """The benchmark whose runs this table only shows; None for a table that is kept."""
    return _load(root / "looks" / (task + ".json")).get("of")


def unsent(root: Path) -> list[str]:
    """The tables here that the workspace does not have all of."""
    from .comparison_store import digest, parts
    found = []
    for path in sorted((root / "tasks").glob("*.json")):
        if looks_at(root, path.stem):
            continue
        mine = parts(root, path.stem)
        seen = _load(root / "synced" / path.name).get("parts", {})
        if any(seen.get("/".join(name), (None, None))[1] != digest(value) for name, value in mine.items()) or unsent_files(root, mine, path.stem):
            found.append(path.stem)
    return found


def _clear(root: Path) -> None:
    gone = root.with_name(f"{root.name}.{os.getpid()}.gone")
    with contextlib.suppress(OSError):
        for one in list(root.iterdir()):
            if one.name not in KEPT:
                gone.mkdir(mode=0o700, exist_ok=True)
                os.replace(one, gone / one.name)
        with contextlib.suppress(OSError):
            root.rmdir()
    shutil.rmtree(gone, ignore_errors=True)


def carry(root: Path, task: str) -> None:
    """Have here what a version up to 0.6 kept of this table on this computer, once."""
    before, mark = root.parent / BEFORE, root / "carried" / (task + ".json")
    if before == root or not TASK.fullmatch(task) or mark.exists() or not (before / "tasks" / (task + ".json")).is_file():
        return
    from .comparison_store import _keep, parts
    found = parts(before, task)
    _keep(root, task, found)
    state = before / "synced" / (task + ".json")
    if state.is_file() and not (root / "synced" / state.name).exists():
        (root / "synced").mkdir(mode=0o700, parents=True, exist_ok=True)
        shutil.copyfile(state, root / "synced" / state.name)
    # What was set aside there is not read back from the workspace as new.
    pages = [name.partition("/")[2] for name in _load(state).get("parts", {}) if name.startswith("page/")]
    copies = [("files", sha) for sha in unsent_files(before, found, task)] + [("replaced", one + ".json") for one in pages if (before / "replaced" / (one + ".json")).is_file()]
    for folder, name in copies:
        (root / folder).mkdir(mode=0o700, parents=True, exist_ok=True)
        if not (root / folder / name).exists():
            shutil.copyfile(before / folder / name, root / folder / name)
    write(mark, {"from": BEFORE})


def carry_all(root: Path) -> None:
    for path in (root.parent / BEFORE / "tasks").glob("*.json"):
        carry(root, path.stem)


def known(root: Path, folder: str, name: str) -> dict:
    """What is remembered outside the tables, here or by a version up to 0.6."""
    return _load(root / folder / (name + ".json")) or (_load(root.parent / BEFORE / folder / (name + ".json")) if root.name != BEFORE else {})


__all__ = ["BEFORE", "Use", "carry", "carry_all", "deliver", "known", "look", "looks_at", "unsent"]

"""A task's table is kept in the member's workspace; here is a copy to work on, for as long as somebody does (comparison_work.py).

The console's side panel and `se` on any computer read the same table. Both sides list their parts (a page, a
question, what a run left, a plan, what the person thinks of a reply) by digest, and only what differs is sent or read. A part changed on two
computers meanwhile is put together field by field, the change made here on top; of two ratings of a reply the later stands. Files a run left are named
with their digests, and sent by themselves (comparison_files.py).

Signed out, or without an answer from the workspace, everything goes on with the copy here, which stays and is sent
the next time. What was last seen there is kept with its account, so signing in as somebody else starts afresh."""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import sys
from collections.abc import Iterator, Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any

import httpx

from .comparison_answers import marks, take_marks
from .comparison_files import send_files
from .comparison_ratings import entries as rated_replies
from .comparison_ratings import take, write
from .comparison_record import change, record
from .comparison_sync import account, headers
from .comparison_tasks import SCOPES, _load
from .errors import CliError

ROUTE = "/v1/tables"
SECONDS = httpx.Timeout(60, connect=5)
TOGETHER, BYTES, LARGEST = 300, 4 * 1024 * 1024, 15 * 1024 * 1024
ROUNDS = 3
AT_ONCE = 256 * 1024  # What a command sends before it goes on: about three seconds on a slow line.
SECTIONS = {"question": "questions", "run": "runs", "cells": "cells"}
BESIDE = {"record": "records", "skills": "skills", "artifacts": "artifacts"}
WHEN = {"rating": "rated_at", "mark": "marked_at"}
Name = tuple[str, str]


def _plain(value: Any) -> Any:
    """As the workspace gives it back: 1.0 is 1 there, and a text has no NUL or half a pair."""
    if isinstance(value, str):
        return value.replace("\0", "\ufffd").encode("utf-8", "replace").decode() if "\0" in value or not _whole(value) else value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, dict):
        return {_plain(k): _plain(v) for k, v in value.items()}
    return [_plain(v) for v in value] if isinstance(value, list) else value


def _whole(text: str) -> bool:
    try:
        text.encode()
    except UnicodeEncodeError:
        return False
    return True


def digest(value: dict) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _json(path: Path) -> Any:
    with suppress(OSError, ValueError):
        if not path.is_symlink():
            return json.loads(path.read_text(encoding="utf-8"))
    return None


def _page(root: Path, key: str) -> dict | None:
    from .comparison import read
    page = read(root, key)
    if page is None or (root / "review-index" / (key + ".json")).is_file():
        return None
    index = _load(root / "task-index" / (key + ".json"))
    return {"page": page, "title": _load(root / "tasks" / (index["task_id"] + ".json")).get("title"), "scope": index["scope"],
            "saved": (root / (key + ".json")).stat().st_mtime_ns // 1000,
            **({"references": index["references"]} if index.get("references") else {}),
            **{name: found for name, found in (("cases", _json(root / "task-index" / "cases" / (key + ".json"))),
                                               *((name, _json(root / folder / (key + ".json"))) for name, folder in BESIDE.items())) if found}}


def parts(root: Path, task: str) -> dict[Name, dict]:
    """Everything this computer has of the table."""
    found: dict[Name, dict] = {}
    for path in (root / "task-index").glob("*.json"):
        if _load(path).get("task_id") == task and (page := _page(root, path.stem)):
            found["page", path.stem] = page
    kept = record(root, task)
    for kind, section in SECTIONS.items():
        found.update({(kind, key): value for key, value in kept.get(section, {}).items() if key})
    if kept.get("because"):
        found["because", "*"] = kept["because"]
    found.update({("plan", one["id"]): {"saved": one["saved"], "plan": one["plan"]} for one in kept.get("plans", [])})
    return {name: _plain(value) for name, value in found.items()} | opinions(root, task)


def opinions(root: Path, task: str) -> dict[Name, dict]:
    """The parts a person changes a click at a time."""
    return {(kind, key): _plain(value) for kind, found in (("rating", rated_replies(root, task)), ("mark", marks(root, task))) for key, value in found.items()}


def _together(theirs: Any, mine: Any) -> Any:
    if isinstance(theirs, dict) and isinstance(mine, dict):
        return {**theirs, **{k: _together(theirs[k], v) if k in theirs else v for k, v in mine.items()}}
    return mine


def _merged(kind: str, theirs: dict, mine: dict) -> dict:
    if kind in WHEN:
        return mine if mine[WHEN[kind]] > theirs[WHEN[kind]] else theirs
    # Pages and plans go by their content: what is there stands, with what only this computer has beside it.
    return {**mine, **theirs} if kind in ("page", "plan") else _together(theirs, mine)


def _put_page(root: Path, task: str, key: str, value: dict) -> None:
    from .comparison import _publish, identity
    page, title, scope = value.get("page"), value.get("title"), value.get("scope")
    if not (isinstance(page, str) and re.fullmatch("[a-f0-9]{64}", key) and identity(page) == key and isinstance(title, str) and scope in SCOPES):
        return
    if not (root / "tasks" / (task + ".json")).exists():
        _publish(root / "tasks", task, json.dumps({"title": title}, ensure_ascii=False))
    index = {"task_id": task, "scope": scope, **({"references": value["references"]} if value.get("references") else {})}
    for folder, found in (("task-index/cases", value.get("cases")), *((folder, value.get(name)) for name, folder in BESIDE.items()), ("task-index", index)):
        if found:
            with suppress(CliError):  # What this computer has beside a page stands.
                _publish(root / folder, key, json.dumps(found, ensure_ascii=False, sort_keys=True))
    _publish(root, key, page)
    if isinstance(saved := value.get("saved"), int):
        os.utime(root / (key + ".json"), ns=(saved * 1000, saved * 1000))


def _keep(root: Path, task: str, found: dict[Name, dict]) -> None:
    for (kind, key), value in found.items():
        if kind == "page":
            _put_page(root, task, key, value)
        elif kind == "rating":
            take(root, task, key, value)
    if given := {key: value for (kind, key), value in found.items() if kind == "mark"}:
        take_marks(root, task, given)
    rest = {name: value for name, value in found.items() if name[0] != "page" and name[0] not in WHEN}
    if not rest:
        return

    def put(kept: dict) -> None:
        for (kind, key), value in rest.items():
            if section := SECTIONS.get(kind):
                kept.setdefault(section, {})[key] = value
            elif kind == "because":
                kept["because"] = value
            elif kind == "plan" and isinstance(value.get("plan"), dict):
                others = [one for one in kept.get("plans", []) if one["id"] != key]
                kept["plans"] = sorted([*others, {"id": key, "saved": value.get("saved") or 0, "plan": value["plan"]}], key=lambda one: one["saved"])
    change(root, task, put)


def _batches(entries: list[dict]) -> Iterator[list[bytes]]:
    batch, size = [], 0
    for entry in entries:
        body = json.dumps(entry, ensure_ascii=False).encode()
        if batch and (len(batch) >= TOGETHER or size + len(body) > BYTES):
            yield batch
            batch, size = [], 0
        batch.append(body)
        size += len(body)
    if batch:
        yield batch


class _Table:
    def __init__(self, task: str, place: Mapping[str, str], client: httpx.Client) -> None:
        self.url, self.headers, self.client = f"{place['eval']}{ROUTE}/{task}/entries", headers(place), client

    def _ask(self, method: str, url: str, body: bytes | None = None) -> dict:
        more = {"content": body, "headers": {**self.headers, "content-type": "application/json"}} if body is not None else {"headers": self.headers}
        answer = self.client.request(method, url, timeout=SECONDS, **more)
        answer.raise_for_status()
        return answer.json()

    def listed(self) -> dict[Name, str]:
        return {(one["kind"], one["key"]): one["digest"] for one in self._ask("GET", self.url)["entries"]}

    def read(self, names: list[Name]) -> dict[Name, tuple[str, dict]]:
        found = {}
        # A page can be megabytes and a question is a line: pages and plans are asked for a few at a time.
        large = [name for name in names if name[0] in ("page", "plan", "run")]
        small = [name for name in names if name not in large]
        for some, step in ((large, 5), (small, TOGETHER)):
            for at in range(0, len(some), step):
                body = json.dumps({"entries": [{"kind": kind, "key": key} for kind, key in some[at:at + step]]}).encode()
                found.update({(one["kind"], one["key"]): (one["digest"], one["value"]) for one in self._ask("POST", self.url + "/read", body)["entries"]})
        return found

    def put(self, entries: list[dict]) -> set[Name]:
        """The ones another computer changed meanwhile."""
        changed: set[Name] = set()
        for batch in _batches(entries):
            changed |= {(one["kind"], one["key"]) for one in self._ask("PATCH", self.url, b'{"entries":[' + b",".join(batch) + b"]}")["changed"]}
        return changed


def bring_together(root: Path, task: str, place: Mapping[str, str], transport: Any = None, client: httpx.Client | None = None, most: int | None = None, told: dict[str, Any] | None = None) -> bool | None:
    """Make the table here and the one in the workspace the same. False when some of it could not be, None when that service keeps no tables.

    With `most`, what is new here is left for a process of its own to send (comparison_work.py) when it is more bytes than that. `told` gets why it could not."""
    from .comparison_work import carry, looks_at
    if looks_at(root, task):
        return True
    carry(root, task)
    if not place:
        return False
    told = {} if told is None else told
    try:
        with contextlib.nullcontext(client) if client else httpx.Client(transport=transport) as asked:
            for _round in range(ROUNDS):  # Again only for what another computer changed in between.
                with _one_at_a_time(root, task):
                    left, whole = _once(root, task, place, _Table(task, place, asked), most)
                if not left:
                    with suppress(httpx.HTTPError, ValueError, KeyError, TypeError, OSError):  # The table stands without them, and they stay here until they are sent.
                        send_files(root, parts(root, task), task, place, asked, most)
                    return whole
    except httpx.HTTPStatusError as error:
        if error.response.status_code == 404:
            return None
        told["workspace_problem"] = f"{error.response.status_code} {_code(error.response)}".strip()
        return False
    except (httpx.HTTPError, ValueError, KeyError, TypeError, OSError, CliError) as error:
        told["workspace_problem"] = type(error).__name__
        return False
    told["workspace_problem"] = "changed_meanwhile"
    return False


@contextlib.contextmanager
def _one_at_a_time(root: Path, task: str) -> Iterator[None]:
    """A command, an open page and what a command left running may each bring the same table together. Between what one of
    them wrote down as the same and what it read, another would put back an older question, and that would be sent as a change."""
    (root / "synced").mkdir(mode=0o700, parents=True, exist_ok=True)
    with (root / "synced" / (task + ".lock")).open("a") as file:
        if sys.platform == "win32":
            import msvcrt
            while True:
                with suppress(OSError):  # It gives up after ten seconds.
                    file.seek(0)
                    msvcrt.locking(file.fileno(), msvcrt.LK_LOCK, 1)
                    break
            try:
                yield
            finally:
                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(file, fcntl.LOCK_EX)
            yield


def _code(answer: httpx.Response) -> str:
    with suppress(ValueError, KeyError, TypeError):
        return str(answer.json()["error"]["code"])
    return ""


def send_opinions(root: Path, task: str, place: Mapping[str, str], client: httpx.Client) -> bool:
    """Send only what the person just thought of the replies, in one request. False when the workspace has not taken it: bring_together() does."""
    from .comparison_work import looks_at
    if looks_at(root, task):
        return True
    if not place:
        return False
    path, who = root / "synced" / (task + ".json"), account(place)
    state = _load(path)
    seen = state.get("parts", {}) if state.get("account") == who else {}
    here = {name: (digest(value), value) for name, value in opinions(root, task).items()}
    fresh = {name: one for name, one in here.items() if seen.get("/".join(name), (None, None))[1] != one[0]}
    try:
        changed = _Table(task, place, client).put([{"kind": kind, "key": key, "base": None, "digest": one, "value": value} for (kind, key), (one, value) in fresh.items()]) if fresh else set()
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return False
    if fresh:
        write(path, {"account": who, "parts": {**seen, **{"/".join(name): [one, one] for name, (one, _value) in fresh.items() if name not in changed}}})
    return not changed


def _once(root: Path, task: str, place: Mapping[str, str], table: _Table, most: int | None = None) -> tuple[set[Name], bool]:
    path, who = root / "synced" / (task + ".json"), account(place)
    state = _load(path)
    # By part: the digest there and the digest here when they were last the same.
    seen: dict[str, list[str]] = state.get("parts", {}) if state.get("account") == who else {}
    # Noted for another account, or for the same one under another name: what was not changed here since is no change of mine.
    others: dict[str, list[str]] = {} if seen else state.get("parts", {})
    there, mine = table.listed(), parts(root, task)
    here = {name: digest(value) for name, value in mine.items()}
    pull: list[Name] = []
    push: dict[Name, str | None] = {}
    both: list[Name] = []
    gone: dict[Name, str] = {}  # The workspace had it and has it no longer, and nothing was changed here since.
    for name in {*there, *here}:
        far, near = there.get(name), here.get(name)
        last_far, last_near = seen.get("/".join(name), (None, None))
        if far == near or (far, near) == (last_far, last_near):
            continue
        aside = name[0] == "page" and near is None and (root / "replaced" / (name[1] + ".json")).is_file()
        if far is None and last_far is not None and name[0] == "page" and near == last_near:
            _set_aside(root, name[1])
        elif there and far is None and last_far is not None and near is not None and near == last_near:
            gone[name] = near
        elif aside and far == last_far:
            push[name] = far  # Corrected here by another page: it goes there too.
        elif aside:
            continue
        elif near is None or far is not None and near in (last_near, others.get("/".join(name), (None, None))[1]):
            pull.append(name)
        elif far is None or far == last_far:
            push[name] = far
        else:
            both.append(name)
    _drop(root, task, [key for kind, key in gone if kind == "question"])
    read = table.read([*pull, *both]) if pull or both else {}
    kept = {name: value for name, (_digest, value) in read.items() if name in pull}
    for name in both:
        if name in read:
            kept[name] = mine[name] = _plain(_merged(name[0], read[name][1], mine[name]))
            if digest(kept[name]) != digest(_plain(read[name][1])):
                push[name] = read[name][0]
    _keep(root, task, kept)
    entries, whole, size, left = [], True, 0, {}
    for name, base in push.items():
        value = mine.get(name)
        entry = {"kind": name[0], "key": name[1], "base": base, "digest": digest(value or {}), "value": value}
        bytes_ = len(json.dumps(value, ensure_ascii=False).encode())
        size += bytes_
        if bytes_ > LARGEST or len(name[1]) > 512:
            whole = False  # It stays here; the rest of the table goes.
        else:
            entries.append(entry)
    if most is not None and size > most:
        entries = [one for one in entries if one["kind"] in WHEN]
        left = {"/".join(name): seen["/".join(name)] for name in push if name[0] not in WHEN and "/".join(name) in seen}  # As they were last the same.
        push = {(one["kind"], one["key"]): one["base"] for one in entries}
    changed = table.put(entries) if entries else set()
    now = {**{name: one for name, one in there.items() if name not in push}, **{(one["kind"], one["key"]): one["digest"] for one in entries if one["value"] is not None}}
    near = {name: digest(value) for name, value in parts(root, task).items()}
    near.update({(one["kind"], one["key"]): one["digest"] for one in entries if (one["kind"], one["key"]) in near})  # Changed again meanwhile: that is sent the next time.
    write(path, {"account": who, "parts": {"/".join(name): [far, near[name]] for name, far in now.items() if name in near and name not in changed
                                          and (far == near[name] or name in pull or name in both or name in push or seen.get("/".join(name)) == [far, near[name]])}
                                          | {"/".join(name): seen["/".join(name)] for name in gone if name in near} | left})
    return changed, whole


def _drop(root: Path, task: str, questions: list[str]) -> None:
    """Questions taken out elsewhere are out here too."""
    if questions:
        change(root, task, lambda kept: [kept.get("questions", {}).pop(key, None) for key in questions])


def _set_aside(root: Path, key: str) -> None:
    (root / "replaced").mkdir(mode=0o700, exist_ok=True)
    with suppress(FileNotFoundError):
        os.replace(root / (key + ".json"), root / "replaced" / (key + ".json"))

"""The files the answers of a table are. The workspace keeps them by content; here is only what somebody is looking at."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import httpx

from .comparison_ratings import write
from .comparison_sync import account, headers
from .comparison_tasks import _load

PIECE = 8 * 1024 * 1024
ASKED = 1000
WAIT = httpx.Timeout(300, connect=5)
SHA256 = re.compile("[a-f0-9]{64}")


def _named(value: Any) -> Iterator[str]:
    if isinstance(value, dict):
        if isinstance(value.get("name"), str) and isinstance(sha := value.get("sha256"), str) and SHA256.fullmatch(sha):
            yield sha
        for one in value.values():
            yield from _named(one)
    elif isinstance(value, list):
        for one in value:
            yield from _named(one)


def _sent(root: Path, task: str) -> Path:
    return root / "uploaded" / (task + ".json")


def unsent_files(root: Path, parts: Mapping[Any, Any], task: str, who: str | None = None) -> dict[str, Path]:
    """The files of the table that are here and, as far as is known here, nowhere else."""
    state = _load(_sent(root, task))
    sent = set(state.get("files", [])) if who is None or state.get("account") == who else set()
    return {sha: place for sha in dict.fromkeys(_named(list(parts.values()))) if sha not in sent and (place := root / "files" / sha).is_file()}


def send_files(root: Path, parts: Mapping[Any, Any], task: str, place: Mapping[str, str], client: httpx.Client, most: int | None = None) -> None:
    """Send what the workspace does not have, each from where it was cut off. With `most`, more bytes than that are left for later."""
    who = account(place)
    here = unsent_files(root, parts, task, who)
    url, told = f"{place['eval']}/v1/tables/{task}/files", headers(place)
    names = list(here)
    for at in range(0, len(names), ASKED):
        some = names[at:at + ASKED]
        answer = client.post(url + "/missing", json={"files": some}, headers=told, timeout=WAIT)
        answer.raise_for_status()
        missing = {one["sha256"]: one["received"] for one in answer.json()["missing"]}
        _remember(root, task, who, [one for one in some if one not in missing])
        if most is not None:
            most -= sum(here[one].stat().st_size - received for one, received in missing.items())
            if most < 0:
                return
        for sha, received in missing.items():
            _send(client, f"{url}/{sha}", told, here[sha], received)
            _remember(root, task, who, [sha])


def send_these(files: Mapping[str, Path], task: str, place: Mapping[str, str], client: httpx.Client) -> None:
    """Send these files by their SHA-256, without what the workspace has."""
    url, told, names = f"{place['eval']}/v1/tables/{task}/files", headers(place), list(files)
    for at in range(0, len(names), ASKED):
        answer = client.post(url + "/missing", json={"files": names[at:at + ASKED]}, headers=told, timeout=WAIT)
        answer.raise_for_status()
        for one in answer.json()["missing"]:
            _send(client, f"{url}/{one['sha256']}", told, files[one["sha256"]], one["received"])


def _remember(root: Path, task: str, who: str, files: list[str]) -> None:
    if files:
        state = _load(_sent(root, task))
        write(_sent(root, task), {"account": who, "files": sorted({*(state.get("files", []) if state.get("account") == who else []), *files})})


def _send(client: httpx.Client, url: str, told: Mapping[str, str], source: Path, received: int) -> None:
    size = source.stat().st_size
    with source.open("rb") as file:
        while True:
            file.seek(received)
            answer = client.put(url, params={"size": size, "offset": received}, content=file.read(PIECE), headers={**told, "content-type": "application/octet-stream"}, timeout=WAIT)
            answer.raise_for_status()
            said = answer.json()
            if said["stored"]:
                return
            if said["received"] == received:  # Not a byte further: it is tried again another time.
                raise httpx.RemoteProtocolError("the file did not get any further")
            received = said["received"]


def fetch_file(root: Path, sha: str, task: str, place: Mapping[str, str], client: httpx.Client) -> bool:
    """Have this file here, from the workspace when it is not."""
    path = root / "files" / sha
    if path.is_file():
        return True
    if not place or not SHA256.fullmatch(sha):
        return False
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    digest = hashlib.sha256()
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as part:
        try:
            with client.stream("GET", f"{place['eval']}/v1/tables/{task}/files/{sha}", headers=headers(place), timeout=WAIT) as answer:
                answer.raise_for_status()
                for block in answer.iter_bytes():
                    digest.update(block)
                    part.write(block)
            part.close()
            if digest.hexdigest() != sha:
                return False
            os.replace(part.name, path)
            _remember(root, task, account(place), [sha])
        except (httpx.HTTPError, OSError):
            return False
        finally:
            part.close()
            Path(part.name).unlink(missing_ok=True)
    return True


def names(place: Mapping[str, str], client: httpx.Client) -> list[dict[str, str]]:
    """The tables of the workspace, the one changed last first. [] when it does not say."""
    try:
        answer = client.get(place["eval"] + "/v1/tables/names", headers=headers(place), timeout=10)
        answer.raise_for_status()
        return [one for one in answer.json()["tables"] if isinstance(one, dict) and isinstance(one.get("task_id"), str) and isinstance(one.get("title"), str)]
    except (httpx.HTTPError, ValueError, KeyError, TypeError, json.JSONDecodeError):
        return []


__all__ = ["fetch_file", "names", "send_files", "send_these", "unsent_files"]

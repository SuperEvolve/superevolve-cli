"""The evaluations this connected computer is asked to run (presence.py asks for them every few seconds).

What is asked for names a table, an agent, a model, a skill and questions. It becomes the arguments of one
command of se itself, never a command of its own, and only after its owner, signed in at the console, let
evaluations run on this computer: the service hands out nothing before that. One runs at a time.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import re
import signal
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from superevolve_sdk import ApiConnectionError, ApiError, Client

from .config import resolve
from .errors import CliError

RUNS_ROUTE = "/v1/local-agents/machines/{machine_id}/runs"
RUN_ROUTE = RUNS_ROUTE + "/{run_id}"
# How often it says that it is still at it: the service takes one that says nothing for 90 seconds as lost.
ALIVE_SECONDS = 20.0
ASK_SECONDS, RETRY_SECONDS, ABSENT_SECONDS = 3.0, 30.0, 600.0
NAME = re.compile(r"[A-Za-z0-9][^\0\r\n]*")


def command(asked: Mapping[str, Any], given: Path | None = None) -> list[str]:
    """The arguments of se for what is asked; ValueError for what could be read as another option."""
    table, harness, model, skill, tasks = (asked.get(key) for key in ("table", "harness", "model", "skill", "tasks"))
    if harness not in ("claude", "codex") or not all(isinstance(one, str) and NAME.fullmatch(one) for one in [table, *filter(None, [model, skill]), *(tasks or [])]):
        raise ValueError
    # A skill is one the agent reads, by name: a path is never followed. One that came with the request is in given.
    if skill and re.search(r"[/\\]|^\.", skill):
        raise ValueError
    skill = str(given) if given else skill
    return ["eval", "run", table, "--harness", harness, "--model-source", "own", *(["-m", model] if model else []), *(["--skill", skill] if skill else []), *(["--tasks", *tasks] if tasks else [])]


def unpacked(asked: Mapping[str, Any], place: Path) -> Path | None:
    """Writes the files of the skill that came with the request below place; ValueError for a path that leaves it."""
    files, name = asked.get("skill_files"), asked.get("skill")
    if files is None:
        return None
    if not isinstance(files, dict) or "SKILL.md" not in files or not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][\w.-]*", name):
        raise ValueError
    folder = place.resolve() / name
    for path, text in files.items():
        parts = str(path).split("/")
        if not isinstance(text, str) or "\\" in path or any(not part or part.startswith(".") or ":" in part for part in parts):
            raise ValueError
        at = folder.joinpath(*parts)
        at.parent.mkdir(parents=True, exist_ok=True)
        at.write_text(text, encoding="utf-8", newline="")
    return folder


def environment(config: Mapping[str, Any], key: str, api: str | None, environ: Mapping[str, str]) -> dict[str, str]:
    """The run is of the workspace and account this computer is connected with, whatever the config file says by now."""
    kept = {**environ, "HOME": config["home"], "SE_AUTO_UPDATE": "0", **({"SE_WORKSPACE_ID": config["workspace_id"]} if config.get("workspace_id") else {})}
    with contextlib.suppress(CliError, OSError):
        if resolve(Path(config["home"]), {}, None).key == key:
            return kept
    return {**kept, "SE_KEY": key, **({"SE_API": api} if api else {})}


def program() -> list[str]:
    return [sys.executable, *([] if getattr(sys, "frozen", False) else ["-I", "-m", "superevolve"])]


class AskedRuns:
    def __init__(self, client: Client, path: dict[str, str], cwd: Path, environ: Mapping[str, str], start: list[str] | None = None) -> None:
        self.client, self.path, self.cwd, self.environ, self.start = client, path, cwd, environ, start or program()
        self.task: asyncio.Task[None] | None = None

    @property
    def busy(self) -> bool:
        return self.task is not None and not self.task.done()

    async def look(self) -> float:
        """Takes the oldest that waits, unless one runs; the seconds until asking again."""
        if self.busy:
            return ASK_SECONDS
        try:
            waiting = (await self.client.get(RUNS_ROUTE, path=self.path))["runs"]
            if not waiting:
                return ASK_SECONDS
            asked = waiting[-1]
            await self.client.post(RUN_ROUTE + "/start", path={**self.path, "run_id": asked["id"]})
        except ApiError as error:  # Taken back, or by another process of this computer: the next look says.
            return ABSENT_SECONDS if error.status == 404 else ASK_SECONDS if error.status == 409 else RETRY_SECONDS
        except (ApiConnectionError, KeyError, TypeError):
            return RETRY_SECONDS
        self.task = asyncio.create_task(self._run(asked))
        return ASK_SECONDS

    async def _say(self, run_id: str, state: str, note: str) -> None:
        for wait in (0, 2, 5, 15) if state != "running" else (0,):
            await asyncio.sleep(wait)
            try:
                await self.client.put(RUN_ROUTE, path={**self.path, "run_id": run_id}, json={"state": state, **({"note": note[-2000:]} if note else {})})
                return
            except ApiError as error:
                if not error.retryable:
                    return
            except ApiConnectionError:
                continue

    async def _run(self, asked: dict[str, Any]) -> None:
        with tempfile.TemporaryDirectory(prefix="se-asked-", ignore_cleanup_errors=True) as place:
            await self._run_in(asked, Path(place))

    async def _run_in(self, asked: dict[str, Any], place: Path) -> None:
        said: list[str] = []
        try:
            arguments = command(asked, unpacked(asked, place))
        except (ValueError, OSError):
            await self._say(asked["id"], "failed", "se cannot run this request")
            return
        try:
            child = await asyncio.create_subprocess_exec(*self.start, *arguments, cwd=self.cwd, env=dict(self.environ), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                                         stderr=subprocess.PIPE, start_new_session=os.name != "nt")
        except OSError as error:
            await self._say(asked["id"], "failed", type(error).__name__)
            return

        async def read() -> None:
            assert child.stderr is not None
            while line := await child.stderr.readline():
                if text := line.decode("utf-8", "replace").strip():
                    said.append(text)
                    del said[:-20]

        reading = asyncio.create_task(read())
        try:
            while True:
                await self._say(asked["id"], "running", said[-1] if said else "")
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(asyncio.shield(reading), ALIVE_SECONDS)
                    break
            code = await child.wait()
            await self._say(asked["id"], "done" if code == 0 else "failed", "" if code == 0 else "\n".join(said[-5:]) or f"exit {code}")
        except asyncio.CancelledError:
            _end(child)
            await child.wait()
            await self._say(asked["id"], "failed", "se on this computer was stopped")
            raise
        finally:
            reading.cancel()

    async def close(self) -> None:
        if self.busy and self.task is not None:
            self.task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self.task


def _end(child: asyncio.subprocess.Process) -> None:
    """The agents it started go with it."""
    with contextlib.suppress(ProcessLookupError, PermissionError):
        if os.name == "nt":
            child.terminate()
        else:
            os.killpg(child.pid, signal.SIGTERM)

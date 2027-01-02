"""What `se` tells SuperEvolve of the commands it runs, so that slow, failing and confusing ones get
fixed: on unless it is turned off (`se telemetry off`, `SE_TELEMETRY=0` or `DO_NOT_TRACK=1`).

One record for each command: its name, whether it only showed help, how it ended (the exit code and
error code), when it started and how long it took, the agent it ran under, the version of `se`, and the
services it called, one entry for each route with the number of calls. Never an argument, a path, what
was typed, read or printed, or anything of a conversation: names come from se's own parser and routes
from the API's contract, with no parameter's value. An agent's conversation id is sent as a digest, to
tell which commands belong together.

After the command has printed its result, the record is written beside the config file and a process
of its own sends what waits there, so a command never waits for it and never fails by it. A record the
service did not take stays for the next command, for a week at most; one sent twice counts once (its
`event_id`). Records wait in a directory for the account and workspace they belong to, so signing in as
somebody else sends nobody else's.

Without a key there is nobody to report for, and nothing is kept. The first record is made after se has
said once that it reports."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import re
import subprocess
import sys
import time
import uuid
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from superevolve_sdk import ApiConnectionError, ApiError, Client, Retry

from . import CLIENT, __version__, install
from .config import Settings, resolve
from .errors import CliError
from .i18n import _
from .output import Output
from .versions import VERSION
from .workers import worker_command

if TYPE_CHECKING:
    import argparse

DIRECTORY = Path(".config") / "superevolve" / "telemetry"
TOLD = "told"
ROUTE = "/v1/cli-usage"
BATCH = 50
ROUTES = 40
KEEP_SECONDS = 7 * 24 * 3600
SEND_SECONDS = 10.0
# What the service takes; a value of another shape is left out rather than have the whole report refused.
_CODE = re.compile(r"[a-z][a-z0-9_]{0,63}")
_REQUEST_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
_OFF = frozenset({"0", "false", "off", "no"})


def switched_off(environ: Mapping[str, str], file: Mapping[str, Any]) -> str | None:
    """What turned it off (a variable's name, or `config`), or None while it is on."""
    if environ.get("SE_TELEMETRY", "").strip().lower() in _OFF:
        return "SE_TELEMETRY"
    if environ.get("DO_NOT_TRACK", "").strip().lower() not in {"", *_OFF}:
        return "DO_NOT_TRACK"
    return "config" if file.get("telemetry") is False else None


# What a person compares and rates stays theirs: of these nothing is reported, and no version is asked for.
PRIVATE = frozenset({"table show", "table review", "table criteria", "table score", "eval table", "eval score", "benchmark review", "benchmark criteria"})


def command_name(parser: argparse.ArgumentParser, words: Sequence[str]) -> str:
    """The command `words` name, as the parser knows it (`benchmark author start`), whether or not the
    rest of the line is right; "" when they name none. Nothing typed is in it but a command's name."""
    names: list[str] = []
    waiting = list(words)
    while (action := next((one for one in parser._actions if one.nargs == "A..."), None)) is not None:
        while waiting and waiting[0].startswith("-"):
            flag = waiting.pop(0)
            if flag in ("--workspace", "--api") and waiting:
                waiting.pop(0)
        choices: Mapping[str, argparse.ArgumentParser] = action.choices  # type: ignore[assignment]
        if not waiting or waiting[0] not in choices:
            break
        names.append(waiting.pop(0))
        parser = choices[names[-1]]
    return " ".join(names)


def caller(environ: Mapping[str, str], *, terminal: bool) -> tuple[str, str | None]:
    """The agent this se runs under and its conversation, from the variables that agent sets."""
    if install.in_sandbox():
        return "flame", environ.get("SE_SESSION_ID")
    if environ.get("CODEX_THREAD_ID") or environ.get("SE_CLIENT") == "codex":
        return "codex", environ.get("CODEX_THREAD_ID")
    if environ.get("CLAUDECODE"):
        return "claude-code", environ.get("CLAUDE_CODE_SESSION_ID")
    if environ.get("CURSOR_AGENT") or environ.get("CURSOR_TRACE_ID"):
        return "cursor", None
    return ("terminal" if terminal else "other"), None


class Recorder:
    """The record of one command, from its start."""

    def __init__(self) -> None:
        self.started_at = datetime.now(UTC)
        self._started = time.monotonic()
        self._routes: dict[tuple[str, str], dict[str, Any]] = {}
        self.command = ""
        self.help = False
        self.error_code: str | None = None
        self.duration_ms: int | None = None

    def finish(self) -> None:
        """The command has printed its result: what se does after it is not the command's time."""
        self.duration_ms = round((time.monotonic() - self._started) * 1000)

    def observe(self, service: str, method: str, route: str, status: int | None, seconds: float, request_id: str | None) -> None:
        entry = self._routes.setdefault((service, f"{method} {route}"), {"calls": 0, "failed": 0, "seconds": 0.0})
        failed = status is None or status >= 400
        entry["calls"] += 1
        entry["seconds"] += seconds
        entry["failed"] += failed
        if failed or not entry["failed"]:  # the last failure, else the last answer
            entry["status"] = status
            entry["request_id"] = request_id if request_id and _REQUEST_ID.fullmatch(request_id) else None

    def record(self, exit_code: int, client: str, conversation: str | None) -> dict[str, Any]:
        record: dict[str, Any] = {
            "event_id": str(uuid.uuid4()), "command": self.command, "help": self.help, "exit_code": exit_code & 0xFF,
            "started_at": self.started_at.isoformat(), "duration_ms": self.duration_ms or 0,
            "client": client, "cli_version": __version__, "requests": [],
        }
        if exit_code != 0 and self.error_code and _CODE.fullmatch(self.error_code):
            record["error_code"] = self.error_code
        if conversation:
            record["conversation"] = hashlib.sha256(conversation.encode()).hexdigest()[:32]
        for (service, operation), entry in list(self._routes.items())[:ROUTES]:
            sent = {"service": service, "operation": operation, "calls": entry["calls"], "failed": entry["failed"], "duration_ms": round(entry["seconds"] * 1000)}
            record["requests"].append({**sent, **{name: entry[name] for name in ("status", "request_id") if entry[name] is not None}})
        return record


def _box(home: Path, settings: Settings, workspace: str | None) -> Path:
    """Where the records of this account and workspace wait."""
    owner = "\n".join((settings.api or "", settings.services.get("eval", ""), settings.key or "", workspace or ""))
    return home / DIRECTORY / hashlib.sha256(owner.encode()).hexdigest()[:32]


def _tell(home: Path, out: Output) -> bool:
    """Says once on this computer that se reports; whether it has been said. A program reading --json
    gets it as a notice; -q asked for nothing but the value, so it waits for a command without it."""
    told = home / DIRECTORY / TOLD
    if told.exists() or install.in_sandbox():
        return True
    if out.quiet:
        return False
    told.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    told.touch()
    out.notice("telemetry", _("se reports which commands run, how long they take and how they end, never their arguments or content. Run se telemetry off to stop it"))
    return True


def _flag(words: Sequence[str], name: str) -> str | None:
    """A common flag's value, also of a line the parser refused."""
    for word, value in zip(words, [*words[1:], ""], strict=True):
        if word == name and value:
            return value
        if word.startswith(f"{name}="):
            return word.partition("=")[2] or None
    return None


def report(recorder: Recorder, exit_code: int, words: Sequence[str], *, home: Path, environ: Mapping[str, str], out: Output) -> None:
    """Keeps the command's record and has it sent. Nothing here reaches the command: a disk that is full
    or a config that cannot be read means no record."""
    if not recorder.command or recorder.command.split()[0] in ("telemetry", "completion") or VERSION.fullmatch(__version__) is None:
        return
    with contextlib.suppress(CliError, OSError):
        settings = resolve(home, environ, _flag(words, "--api"))
        if settings.key is None or settings.api is None or switched_off(environ, settings.file) or not _tell(home, out):
            return
        client, conversation = caller(environ, terminal=out.stdout.isatty())
        workspace = _flag(words, "--workspace") or environ.get("SE_WORKSPACE_ID") or None
        box = _box(home, settings, workspace)
        box.mkdir(mode=0o700, parents=True, exist_ok=True)
        record = recorder.record(exit_code, client, conversation)
        part = box / f"{record['event_id']}.tmp"
        part.write_text(json.dumps(record), encoding="utf-8")
        part.replace(part.with_suffix(".json"))
        launch({"directory": str(box), "api": settings.api, "services": settings.services, "key": settings.key, "workspace_id": workspace})


def launch(config: dict[str, Any]) -> None:
    """Starts the process that sends what waits; the key goes on its standard input. It works from the
    root: Windows does not let the directory a process works in be removed."""
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    process = subprocess.Popen(worker_command("telemetry"), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               start_new_session=True, creationflags=flags, cwd=Path(config["directory"]).anchor)
    assert process.stdin is not None
    with process.stdin as pipe:
        pipe.write(json.dumps(config).encode())
    process.returncode = 0  # left to itself: Python would otherwise warn that it still runs


async def send(config: dict[str, Any], transport: Any = None) -> None:
    """Sends what waits in the directory, oldest first, and removes what the service took or refused for
    good. What it could not take now stays for the next command."""
    box = Path(config["directory"])
    waiting: list[tuple[Path, dict[str, Any]]] = []
    for path in sorted(box.glob("*.json"), key=lambda one: one.stat().st_mtime if one.exists() else 0):
        with contextlib.suppress(OSError):
            if time.time() - path.stat().st_mtime > KEEP_SECONDS:
                path.unlink(missing_ok=True)
                continue
            try:
                waiting.append((path, json.loads(path.read_text(encoding="utf-8"))))
            except ValueError:
                path.unlink(missing_ok=True)
    client = Client(base_url=config["api"], services=config["services"], api_key=config["key"], workspace_id=config["workspace_id"], client=CLIENT,
                    retry=Retry(attempts=1), timeout=SEND_SECONDS, transport=transport)
    async with client:
        for start in range(0, len(waiting), BATCH):
            batch = waiting[start:start + BATCH]
            try:
                await client.post(ROUTE, json={"commands": [record for _path, record in batch]})
            except ApiConnectionError:
                return
            except ApiError as error:
                if error.retryable or error.status is None or error.status >= 500:
                    return
            for path, _record in batch:
                path.unlink(missing_ok=True)


def main() -> int:
    asyncio.run(send(json.load(sys.stdin)))
    return 0


def forget(home: Path) -> None:
    """Drops every record not sent yet."""
    for path in (home / DIRECTORY).glob("*/*.json"):
        path.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())

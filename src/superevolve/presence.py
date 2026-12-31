"""The background process of `se agent connect`: keeps this computer's agents online in the workspace.

Every few seconds it looks at the agents and their skills directories again. It reports the whole
computer (PUT /v1/local-agents/machines/{id}) when what it found changed, and otherwise every
`heartbeat_seconds` the service asked for, which is how the service knows the computer is still
there. A heartbeat over plain HTTPS rather than a held connection: a laptop that sleeps or changes
network simply misses a beat and comes back with the next one, nothing has to notice a dead socket,
the report is the same request whether something changed or not, and the service keeps no
per-connection state, so any of its instances answers.

The icons the plugins and skills declare (icons.py) go in a request of their own, once at the start and
again only when one changes. A service that does not take them leaves the rest as it is.

A skill's text stays here until its owner opens the skill in the console. The process asks every few
seconds which skills are asked for, by agent and name, and answers each with its SKILL.md.

It also asks which evaluations its owner wants run here, and runs them (asked_runs.py).

What it is doing is in status.json beside it; it stops when the file `stop` appears there. The key
reaches it once, on its standard input, and never its command line or the environment.

It also starts se's own update now and then (autoupdate.py); the new se takes its place.

Started at sign-in (autostart.py) it is `--resume <directory>`: what to report comes from launch.json
there, which holds no key, and the key from the config file `se login` wrote.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import sys
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from superevolve_sdk import ApiConnectionError, ApiError, Client

from . import CLIENT, __version__, autoupdate
from .asked_runs import AskedRuns, environment
from .config import resolve
from .errors import CliError
from .icons import icons_digest, icons_of
from .local_agents import NEWER_KINDS, report, skill_text
from .workers import check_pid

ROUTE = "/v1/local-agents/machines/{machine_id}"
ICONS_ROUTE = ROUTE + "/icons"
READS_ROUTE = ROUTE + "/skill-reads"
LAUNCH = "launch.json"
# How often the skills directories are looked at again: a new skill shows in the console within this.
LOOK_SECONDS = 5.0
# How often it asks which skills are opened in the console: somebody is waiting for the text.
READ_SECONDS = 3.0
# Asking again after the service did not answer, or does not have this yet.
READ_RETRY_SECONDS = 30.0
READ_ABSENT_SECONDS = 600.0
# Waiting to try again after the service did not answer: doubling up to the heartbeat.
FIRST_RETRY_SECONDS = 5.0


def digest(body: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def write_status(root: Path, record: dict[str, Any]) -> None:
    part = root / "status.tmp"
    part.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
    part.replace(root / "status.json")


def summary(body: dict[str, Any]) -> list[dict[str, Any]]:
    """What status.json says of the agents: each kind and its skills' names."""
    return [{"kind": agent["kind"], "skills": [skill["name"] for skill in agent["skills"]]} for agent in body["agents"]]


async def send_report(client: Client, path: dict[str, str], body: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """The service's answer and the report it took. A service that does not know a newer kind of agent
    refuses the whole report, so the others are sent again without it and stay online."""
    try:
        return await client.put(ROUTE, path=path, json=body), body
    except ApiError as error:
        known = [agent for agent in body["agents"] if agent["kind"] not in NEWER_KINDS]
        if error.status != 400 or not known or len(known) == len(body["agents"]):
            raise
    body = {**body, "agents": known}
    return await client.put(ROUTE, path=path, json=body), body


async def send_icons(client: Client, path: dict[str, str], icons: list[dict[str, str]]) -> bool:
    """Whether the service has answered for these icons: taken, or refused in a way that sending
    them again would not change. Never a reason to stop or to say the computer is offline."""
    try:
        await client.put(ICONS_ROUTE, path=path, json={"icons": icons})
    except ApiError as error:
        return not error.retryable and error.status is not None and 400 <= error.status < 500
    except ApiConnectionError:
        return False
    return True


async def answer_reads(client: Client, path: dict[str, str], home: Path, project: Path | None) -> float:
    """Answers the skills asked for; the seconds until asking again. Like the icons, never a reason to
    stop or to say the computer is offline: the report is what tells that."""
    try:
        reads = (await client.get(READS_ROUTE, path=path))["reads"]
    except ApiError as error:
        return READ_ABSENT_SECONDS if error.status == 404 else READ_RETRY_SECONDS
    except (ApiConnectionError, KeyError, TypeError):
        return READ_RETRY_SECONDS
    for read in reads:
        found = skill_text(str(read.get("kind")), str(read.get("name")), home, project, os.environ)
        body = {"state": "unavailable"} if found is None else {"state": "ready", "text": found[0], "truncated": found[1]}
        try:
            await client.put(READS_ROUTE + "/{read_id}", path={**path, "read_id": read["id"]}, json=body)
        except (ApiError, ApiConnectionError):  # asked again or past its time; what still waits is listed next time
            continue
    return READ_SECONDS


async def keep_online(config: dict[str, Any], client: Client, notify: Callable[..., None], stopped: Callable[[], bool],
                      sleep: Callable[[float], Awaitable[None]] = asyncio.sleep, clock: Callable[[], float] = time.monotonic,
                      update: Callable[[], object] = lambda: None, runs: AskedRuns | None = None) -> None:
    """Reports until `stopped()`; returns early only when the service refuses the computer for good
    (a key it no longer takes, a workspace the key is not in). `config` carries what the first
    report, made by `se agent connect` itself, found and was told."""
    home, project = Path(config["home"]), (Path(config["project"]) if config.get("project") else None)
    path = {"machine_id": config["machine_id"]}
    heartbeat = float(config["heartbeat_seconds"])
    sent, sent_at, retry = config["digest"], clock(), FIRST_RETRY_SECONDS
    due = clock() + LOOK_SECONDS
    icons_sent = icons_digest([])
    read_due = clock() + READ_SECONDS
    update_due = clock() + autoupdate.LOOK_SECONDS
    runs_due = clock() + READ_SECONDS
    while not stopped():
        if runs is not None and clock() >= runs_due:
            runs_due = clock() + await runs.look()
        if clock() >= update_due and not (runs and runs.busy):  # A newer se takes this process's place, and what it runs with it.
            update()
            update_due = clock() + autoupdate.LOOK_SECONDS
        if clock() >= read_due:
            wait = await answer_reads(client, path, home, project)
            read_due = clock() + wait
        if clock() < due:
            await sleep(0.25)
            continue
        icons = icons_of(home, os.environ, project)
        if (icons_found := icons_digest(icons)) != icons_sent and await send_icons(client, path, icons):
            icons_sent = icons_found
        body = report(home, os.environ, config["name"], project)
        found = digest(body)
        if found == sent and clock() - sent_at < heartbeat:
            due = clock() + LOOK_SECONDS
            continue
        try:
            answer, taken = await send_report(client, path, body)
        except ApiError as error:
            if error.status is not None and 400 <= error.status < 500 and not error.retryable:
                notify("failed", error=error.code or f"http_{error.status}")
                return
            notify("reconnecting", cause=error.code or f"http_{error.status}")
            due, retry = clock() + retry, min(retry * 2, heartbeat)
            continue
        except ApiConnectionError:
            notify("reconnecting", cause="connection_failed")
            due, retry = clock() + retry, min(retry * 2, heartbeat)
            continue
        sent, sent_at, retry = found, clock(), FIRST_RETRY_SECONDS
        heartbeat = float(answer.get("heartbeat_seconds", heartbeat))
        notify("online", agents=summary(taken), reported_at=int(time.time()))
        due = clock() + LOOK_SECONDS


async def worker(config: dict[str, Any]) -> None:
    root = Path(config.pop("directory"))
    record: dict[str, Any] = {key: config[key] for key in ("machine_id", "name", "workspace_id", "project", "api")}
    record["version"] = __version__
    record["site"] = config.get("site")
    record["config_mtime"] = config.get("config_mtime")
    record.update(pid=os.getpid(), state="online", agents=config.pop("agents"), reported_at=int(time.time()))

    def notify(state: str, **fields: Any) -> None:
        if state == "online":
            record.pop("cause", None)
        record.update(fields, state=state)
        write_status(root, record)

    notify("online")
    api, key = config.pop("api"), config.pop("key")
    client = Client(base_url=api, services=config.pop("services"), api_key=key,
                    workspace_id=config["workspace_id"], client=CLIENT)
    try:
        async with client:
            runs = AskedRuns(client, {"machine_id": config["machine_id"]}, Path(config["project"] or config["home"]), environment(config, key, api, os.environ))
            try:
                await keep_online(config, client, notify, lambda: (root / "stop").exists(),
                                  update=lambda: autoupdate.start(Path(config["home"]), os.environ), runs=runs)
            finally:
                await runs.close()
        if record["state"] != "failed":
            notify("stopped")
    except Exception as error:
        notify("failed", error="agent_worker_failed", cause=type(error).__name__)
        raise


def running(root: Path) -> bool:
    """Whether a process already keeps this computer's agents online."""
    try:
        status = json.loads((root / "status.json").read_text(encoding="utf-8"))
        if status.get("state") not in ("online", "reconnecting"):
            return False
        check_pid(int(status["pid"]))
    except PermissionError:
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return True


def resume_config(root: Path) -> dict[str, Any] | None:
    """What the process started at sign-in runs with: launch.json and the key of the config file
    (never the environment's). None when there is nothing to resume or no key to resume with."""
    try:
        launch = json.loads((root / LAUNCH).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (root / "stop").exists():
        return None
    try:
        settings = resolve(Path(launch["home"]), {}, None)
    except (CliError, KeyError, TypeError):
        return None
    if settings.key is None or (launch.get("site") and launch["site"] != settings.console):
        return None
    return {**launch, "config_mtime": settings.path.stat().st_mtime_ns, "directory": str(root), "key": settings.key, "api": settings.api, "services": settings.services,
            "digest": "", "agents": launch.get("agents", [])}


def main(argv: list[str]) -> int:
    if argv[:1] == ["--resume"] and len(argv) == 2:
        root = Path(argv[1])
        if running(root):
            return 0
        config = resume_config(root)
        if config is None:
            return 0
        asyncio.run(worker(config))
        return 0
    asyncio.run(worker(json.load(sys.stdin)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

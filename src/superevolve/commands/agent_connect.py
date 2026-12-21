"""se agent connect|status|disconnect: this computer's agents (Claude Code, Codex, Cursor, Antigravity,
Trae) online in the workspace, with the skills each reads, so the web console and the hosted agent see
them. `connect` reports them once and leaves a process in the background that keeps them online
(presence.py); `status` reads what that process is doing; `disconnect` stops it and takes them offline.
Only each skill's name and description leave the computer (local_agents.py)."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from ..context import Context
from ..errors import AUTH, FAILED, UNAVAILABLE, CliError, usage
from ..i18n import _, ngettext
from ..local_agents import LABELS, machine_name, report
from ..output import Result, Table
from ..presence import ROUTE, digest, summary

# The environment the background process keeps: what finding programs and reaching the service need.
KEPT_ENVIRONMENT = {"PATH", "HOME", "TMPDIR", "TEMP", "TMP", "SYSTEMROOT", "SSL_CERT_FILE", "SSL_CERT_DIR",
                    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "CODEX_HOME"}


def register(sub: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    connect = sub.add_parser("connect", parents=[common], help=_("connect the agents on this computer to the workspace, with their skills, and keep them online in the background"),
                             description=_("Finds Claude Code, Codex, Cursor, Antigravity and Trae on this computer and the skills each one reads, reports "
                                           "them to the workspace and keeps them online in the background, so the web console shows them. Only each "
                                           "skill's name and description are sent, never its files. Connecting again replaces what runs."))
    connect.add_argument("--project", action="store_true", help=_("also report the skills of the project in the current directory (.claude/skills and so on)"))
    connect.add_argument("--name", help=_("the name the console shows for this computer; defaults to its host name"))
    connect.set_defaults(handler=connect_command)
    status = sub.add_parser("status", parents=[common], help=_("on this computer: whether its agents are connected, and what was last reported"))
    status.set_defaults(handler=status_command)
    disconnect = sub.add_parser("disconnect", parents=[common], help=_("stop keeping this computer's agents online and take them offline now"))
    disconnect.set_defaults(handler=disconnect_command)


def _root(context: Context) -> Path:
    return context.settings.path.parent / "agents"


def _machine_id(root: Path) -> str:
    """This computer's id, drawn once and kept beside the config file."""
    path = root / "machine.json"
    try:
        machine_id = json.loads(path.read_text(encoding="utf-8"))["machine_id"]
        if isinstance(machine_id, str) and len(machine_id) == 32 and all(c in "0123456789abcdef" for c in machine_id):
            return machine_id
    except (OSError, ValueError, KeyError, TypeError):
        pass
    machine_id = secrets.token_hex(16)
    path.write_text(json.dumps({"machine_id": machine_id}) + "\n", encoding="utf-8")
    return machine_id


def read_status(root: Path) -> dict[str, Any] | None:
    """What the background process last wrote; a process that is gone is `failed`."""
    try:
        status = json.loads((root / "status.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if status.get("state") not in ("stopped", "failed"):
        try:
            os.kill(int(status["pid"]), 0)
        except (ProcessLookupError, KeyError, ValueError, TypeError):
            status.update(state="failed", error="agent_process_exited")
        except PermissionError:
            pass
    return status


async def _stop(root: Path) -> dict[str, Any] | None:
    """Stops the background process, if one runs, and waits for it to say so; the status it ends with."""
    status = read_status(root)
    if status is None or status["state"] in ("stopped", "failed"):
        return status
    (root / "stop").touch(mode=0o600)
    for _attempt in range(80):
        await asyncio.sleep(0.1)
        status = read_status(root)
        if status is None or status["state"] in ("stopped", "failed"):
            return status
    raise CliError("agent_stop_timeout", _("the background process did not confirm that it stopped: check se agent status again"), UNAVAILABLE)


def _agents_text(agents: list[dict[str, Any]]) -> str:
    return _(", ").join(ngettext("{agent} ({count} skill)", "{agent} ({count} skills)", len(a["skills"])).format(agent=LABELS.get(a["kind"], a["kind"]), count=len(a["skills"]))
                        for a in agents)


async def connect_command(context: Context, args: argparse.Namespace) -> Result:
    if context.environ.get("SE_SESSION_ID"):
        raise usage(_("connect the agents from a terminal on your own computer, not from a hosted session"))
    settings = context.settings
    if settings.key is None or (settings.api is None and "eval" not in settings.services):
        raise CliError("not_configured", _("run se login first, or set SE_API and SE_KEY"), AUTH)
    name = " ".join((args.name or machine_name()).split())[:64]
    if not name:
        raise usage(_("the computer's name is empty"))
    root = _root(context)
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    await _stop(root)
    project = context.cwd if args.project else None
    environ = {key: value for key, value in context.environ.items() if key in KEPT_ENVIRONMENT}
    body = report(context.home, environ, name, project)
    if not body["agents"]:
        return Result(data={"agents": []}, exit_code=FAILED, brief="0", lines=[
            _("No agent found on this computer: se looks for Claude Code, Codex, Cursor, Antigravity and Trae. Install one, then connect again.")])
    machine_id = _machine_id(root)
    async with context.client() as client:
        answer = await client.put(ROUTE, path={"machine_id": machine_id}, json=body)
    config = {
        "directory": str(root), "home": str(context.home), "project": str(project) if project else None, "name": name, "machine_id": machine_id,
        "workspace_id": answer["workspace_id"], "heartbeat_seconds": answer["heartbeat_seconds"], "digest": digest(body), "agents": summary(body),
        "api": settings.api, "services": settings.services, "key": settings.key,
    }
    status = await asyncio.to_thread(spawn, root, config, environ)
    agents = [{"kind": agent["kind"], "skills": agent["skills"]} for agent in body["agents"]]
    data = {"machine_id": machine_id, "name": name, "workspace_id": answer["workspace_id"], "agents": agents, "pid": status["pid"]}
    count = len(agents)
    return Result(data=data, brief=str(count), lines=[
        ngettext("Connected {count} agent of {name} to workspace {workspace}: {agents}", "Connected {count} agents of {name} to workspace {workspace}: {agents}", count)
        .format(count=count, name=name, workspace=answer["workspace_id"], agents=_agents_text(summary(body))),
        _("Only each skill's name and description were sent. se keeps them online in the background and reports a changed skill within seconds; "
          "run se agent disconnect to stop."),
    ])


def spawn(root: Path, config: dict[str, Any], environ: dict[str, str]) -> dict[str, Any]:
    """Starts the background process and waits until it says it runs; the key goes on its standard
    input, never its command line or environment."""
    (root / "stop").unlink(missing_ok=True)
    (root / "status.json").unlink(missing_ok=True)
    kept = {key: value for key, value in os.environ.items() if key.upper() in KEPT_ENVIRONMENT}
    proc = subprocess.Popen([sys.executable, "-I", "-m", "superevolve.presence"], env={**kept, **environ},
                            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, cwd=root)
    try:
        assert proc.stdin is not None
        proc.stdin.write(json.dumps(config).encode())
        proc.stdin.close()
        for _attempt in range(100):
            status = read_status(root)
            if status and status.get("pid") == proc.pid:
                return status
            if proc.poll() is not None:
                break
            time.sleep(0.1)
        raise CliError("agent_process_failed", _("the background process that keeps the agents online did not start"), FAILED)
    except BaseException:
        if proc.poll() is None:
            proc.terminate()
        raise


async def status_command(context: Context, args: argparse.Namespace) -> Result:
    status = read_status(_root(context))
    if status is None or status.get("state") == "stopped":
        return Result(data={"connected": False, **(status or {})}, lines=[_("This computer's agents are not connected: run se agent connect")], brief="")
    connected = status["state"] in ("online", "reconnecting")
    rows = [[LABELS.get(agent["kind"], agent["kind"]), str(len(agent["skills"])), _(", ").join(agent["skills"][:8]) + ("…" if len(agent["skills"]) > 8 else "")]
            for agent in status.get("agents", [])]
    lines = [_("{name} in workspace {workspace}: {state}").format(name=status.get("name", ""), workspace=status.get("workspace_id", ""), state=status["state"])]
    if status.get("error") or status.get("cause"):
        lines.append(_("Reason: {reason}").format(reason=status.get("error") or status.get("cause")))
    return Result(data={"connected": connected, **status}, lines=lines, brief=status["state"],
                  table=Table(headers=[_("Agent"), _("Skills"), _("Names")], rows=rows, right=frozenset({1})) if rows else None)


async def disconnect_command(context: Context, args: argparse.Namespace) -> Result:
    root = _root(context)
    status = await _stop(root)
    if status is None or "machine_id" not in status:
        return Result(data={"disconnected": False}, lines=[_("This computer's agents were not connected; nothing changed")], brief="")
    # The process is stopped first: were the service not to answer now, it would take the agents
    # offline anyway once it stops hearing from them, and running this again tells it at once.
    async with context.client(workspace_id=status.get("workspace_id")) as client:
        await client.delete(ROUTE, path={"machine_id": status["machine_id"]})
    (root / "status.json").unlink(missing_ok=True)
    return Result(data={"disconnected": True, "machine_id": status["machine_id"], "workspace_id": status.get("workspace_id")},
                  lines=[_("Disconnected {name}: its agents are offline in workspace {workspace}").format(name=status.get("name", ""), workspace=status.get("workspace_id", ""))],
                  brief=status["machine_id"])


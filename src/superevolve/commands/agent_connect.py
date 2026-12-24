"""se connect --site URL --workspace ID signs in before connecting, or verifies and reuses the active connection.
se agent connect|status|disconnect|skills: this computer's agents (Claude Code, Codex, Cursor,
Antigravity, Trae, WorkBuddy, DeepSeek Harness) online in the workspace, with the skills each reads, so the web console
and the hosted agent see them. `connect` reports them once, leaves a process in the background that
keeps them online (presence.py) and has it started again at sign-in (autostart.py); `status` reads
what that process is doing; `disconnect` stops it, takes them offline and the sign-in entry away.
`skills` lists what is online, with each skill's description, from anywhere the key works, the hosted
agent's sandbox included. Only each skill's name, description and source, and the icons plugins and skills declare, leave the computer (local_agents.py, icons.py)."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import secrets
import subprocess
import tempfile
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

from .. import __version__, autostart
from ..context import Context
from ..errors import AUTH, FAILED, UNAVAILABLE, CliError, usage
from ..i18n import _, ngettext
from ..local_agents import LABELS, machine_name, report
from ..output import Result, Table, width
from ..presence import LAUNCH, ROUTE, digest, send_report, summary
from ..side_panel import open_skills
from ..workers import check_pid, worker_command
from .auth import login_command

# The environment the background process keeps: what finding programs and reaching the service need.
KEPT_ENVIRONMENT = {"PATH", "HOME", "TMPDIR", "TEMP", "TMP", "SYSTEMROOT", "SSL_CERT_FILE", "SSL_CERT_DIR",
                    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "CODEX_HOME", "DSH_HOME", "DSH_AGENTS_HOME"}


def register_site(sub: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    connect = sub.add_parser("connect", parents=[common], help=_("sign in to a site and connect this computer to a workspace"))
    connect.add_argument("--site", required=True, metavar="URL", help=_("the website that gave you the connection guide"))
    connect.add_argument("--no-autostart", action="store_true", help=_("do not start keeping them online again when you sign in to this computer"))
    connect.set_defaults(handler=site_connect, project=False, name=None, key=None, service=[], console=None)


def _skill_index(agents: list[dict[str, Any]]) -> dict[str, list[str]]:
    # Cloud rows are ordered by connection time, while the local watcher uses discovery order.
    return {agent["kind"]: sorted(agent["skills"]) for agent in agents}


async def site_connect(context: Context, args: argparse.Namespace) -> Result:
    workspace = context.environ.get("SE_WORKSPACE_ID")
    if not workspace or context.environ.get("SE_SESSION_ID"):
        raise usage(_("run se connect --site URL --workspace ID on your computer"))
    await login_command(context, args)
    # Login saves the selected site's service addresses. Discard the pre-login cached settings.
    current = replace(context)
    return await connect_command(current, args)


def register(sub: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    connect = sub.add_parser("connect", parents=[common], help=_("connect the agents on this computer to the workspace, with their skills, and keep them online in the background"),
                             description=_("Finds Claude Code, Codex, Cursor, Antigravity, Trae, WorkBuddy and DeepSeek Harness on this computer and the skills each one reads, "
                                           "plugins' included, reports them to the workspace and keeps them online in the background, also after a restart, "
                                           "so the web console shows them. Only each skill's name, description and source (its plugin or GitHub repository) and the icon it declares are sent, and its SKILL.md only when you open that skill in the console, never its other files. Connecting again replaces what runs."))
    connect.add_argument("--project", action="store_true", help=_("also report the skills of the project in the current directory (.claude/skills and so on)"))
    connect.add_argument("--name", help=_("the name the console shows for this computer; defaults to its host name"))
    connect.add_argument("--no-autostart", action="store_true", help=_("do not start keeping them online again when you sign in to this computer"))
    connect.set_defaults(handler=connect_command)
    status = sub.add_parser("status", parents=[common], help=_("on this computer: whether its agents are connected, and what was last reported"))
    status.set_defaults(handler=status_command)
    disconnect = sub.add_parser("disconnect", parents=[common], help=_("stop keeping this computer's agents online and take them offline now"))
    disconnect.set_defaults(handler=disconnect_command)
    skills = sub.add_parser("skills", parents=[common], help=_("list the agents connected from your computers and the skills each reads, with their descriptions"),
                            description=_("Lists what se agent connect keeps online: each agent, the computer it is on and its skills, each with its "
                                          "description. Works wherever the key works, a hosted session included, so the hosted agent can read them."))
    skills.add_argument("-o", "--output", help=_("save the agents and skills as JSON and report the count"))
    skills.add_argument("--kind", choices=sorted(LABELS), help=_("only show connected agents of this kind"))
    skills.add_argument("--all", action="store_true", help=_("also list the agents other members of the workspace connected"))
    skills.set_defaults(handler=skills_command)


def root_of(context: Context) -> Path:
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
            check_pid(int(status["pid"]))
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


async def connect_command(context: Context, args: argparse.Namespace) -> Result:
    if context.environ.get("SE_SESSION_ID"):
        raise usage(_("connect the agents from a terminal on your own computer, not from a hosted session"))
    settings = context.settings
    if settings.key is None or (settings.api is None and "eval" not in settings.services):
        raise CliError("not_configured", _("run se login first, or set SE_API and SE_KEY"), AUTH)
    workspace = context.environ.get("SE_WORKSPACE_ID")
    from_file = settings.key_from == str(settings.path)
    config_mtime = settings.path.stat().st_mtime_ns if from_file else None
    if workspace and from_file and settings.console and not args.name and not args.project:
        status = read_status(root_of(context))
        # A process an older se left running is replaced: it reports only what that version knew of.
        if (status and status.get("version") == __version__ and status.get("config_mtime") == config_mtime
                and status.get("state") == "online" and status.get("workspace_id") == workspace
                and status.get("api") == settings.api and not status.get("project")
                and status.get("site") == settings.console and status.get("machine_id")
                and autostart.installed(context.home) == (not args.no_autostart)):
            async with context.client() as client:
                listing = await client.get("/v1/local-agents")
            mine = [a for a in listing["agents"] if a.get("mine") is True and a["machine"]["id"] == status["machine_id"]]
            if (mine and 0 <= time.time() - status.get("reported_at", 0) < listing.get("offline_after_seconds", 90)
                    and _skill_index(summary({"agents": mine})) == _skill_index(status["agents"])):
                return _receipt(status, mine, not args.no_autostart, reused=True)
    name = " ".join((args.name or machine_name()).split())[:64]
    if not name:
        raise usage(_("the computer's name is empty"))
    root = root_of(context)
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    project = context.cwd if args.project else None
    environ = {key: value for key, value in context.environ.items() if key in KEPT_ENVIRONMENT}
    body = report(context.home, environ, name, project)
    if not body["agents"]:
        return Result(data={"agents": []}, exit_code=FAILED, brief="0", lines=[
            _("No agent found on this computer: se looks for Claude Code, Codex, Cursor, Antigravity, Trae, WorkBuddy and DeepSeek Harness. Install one, then connect again.")])
    machine_id = _machine_id(root)
    async with context.client() as client:
        answer, taken = await send_report(client, {"machine_id": machine_id}, body)
    if (answer.get("workspace_id") != context.environ.get("SE_WORKSPACE_ID", answer.get("workspace_id"))
            or answer.get("machine_id", machine_id) != machine_id):
        raise CliError("invalid_response", _("The connection receipt does not match this workspace or computer."), UNAVAILABLE)
    await _stop(root)
    config = {
        "site": settings.console, "config_mtime": config_mtime, "directory": str(root), "home": str(context.home), "project": str(project) if project else None, "name": name, "machine_id": machine_id,
        "workspace_id": answer["workspace_id"], "heartbeat_seconds": answer["heartbeat_seconds"], "digest": digest(body), "agents": summary(taken),
        "api": settings.api, "services": settings.services, "key": settings.key,
    }
    status = await asyncio.to_thread(spawn, root, config, environ)
    launch = {key: config[key] for key in ("site", "home", "project", "name", "machine_id", "workspace_id", "heartbeat_seconds", "agents")}
    _write_private(root / LAUNCH, json.dumps(launch, ensure_ascii=False))
    started_at_sign_in = False
    note = None
    if args.no_autostart:
        autostart.remove(context.home)
    elif settings.key_from != str(settings.path):
        autostart.remove(context.home)
        note = _("It is not started again at sign-in: the key comes from {source}, not from the config file se login writes.").format(source=settings.key_from)
    else:
        kept = {key: value for key, value in os.environ.items() if key.upper() in KEPT_ENVIRONMENT}
        autostart.install(context.home, root, {**kept, **environ})
        started_at_sign_in = True
    return _receipt({**config, "pid": status["pid"]}, taken["agents"], started_at_sign_in, note)


def _receipt(status: dict[str, Any], rows: list[dict[str, Any]], started_at_sign_in: bool, note: str | None = None, *, reused: bool = False) -> Result:
    agents = [{"kind": agent["kind"], "skills": agent["skills"]} for agent in rows]
    name, machine_id = status["name"], status["machine_id"]
    data = {"machine_id": machine_id, "name": name, "workspace_id": status["workspace_id"], "agents": agents,
            "pid": status["pid"], "autostart": started_at_sign_in, "reused": reused}
    count = len(agents)
    labels = [LABELS.get(agent["kind"], agent["kind"]) for agent in agents]
    column = max(map(width, labels), default=0)
    return Result(data=data, brief=str(count), lines=[line for line in [
        ngettext("✓ Connected {count} agent of {name} to workspace {workspace}", "✓ Connected {count} agents of {name} to workspace {workspace}", count)
        .format(count=count, name=name, workspace=status["workspace_id"]),
        *(f"    {label}{' ' * (column - width(label))}  " + ngettext("{count} skill", "{count} skills", len(agent["skills"])).format(count=len(agent["skills"]))
          for label, agent in zip(labels, agents, strict=True)),
        _("Only each skill's name, description and source (its plugin or GitHub repository) and the icon it declares are sent, and its SKILL.md only when you open that skill in the console. se keeps them online in the background and reports a changed skill within seconds; "
          "run se agent disconnect to stop."),
        _("It starts again when you sign in to this computer.") if started_at_sign_in else note,
    ] if line])


def _write_private(path: Path, text: str) -> None:
    part = path.with_name(path.name + ".tmp")
    part.write_text(text, encoding="utf-8")
    os.chmod(part, 0o600)
    part.replace(path)


def spawn(root: Path, config: dict[str, Any], environ: dict[str, str]) -> dict[str, Any]:
    """Starts the background process and waits until it says it runs; the key goes on its standard
    input, never its command line or environment."""
    (root / "stop").unlink(missing_ok=True)
    (root / "status.json").unlink(missing_ok=True)
    kept = {key: value for key, value in os.environ.items() if key.upper() in KEPT_ENVIRONMENT}
    proc = subprocess.Popen(worker_command("presence"), env={**kept, **environ},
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
    status = read_status(root_of(context))
    at_sign_in = autostart.installed(context.home)
    if status is None or status.get("state") == "stopped":
        return Result(data={"connected": False, **(status or {})}, lines=[_("This computer's agents are not connected: run se agent connect")], brief="")
    connected = status["state"] in ("online", "reconnecting")
    rows = [[LABELS.get(agent["kind"], agent["kind"]), str(len(agent["skills"])), _(", ").join(agent["skills"][:8]) + ("…" if len(agent["skills"]) > 8 else "")]
            for agent in status.get("agents", [])]
    lines = [_("{name} in workspace {workspace}: {state}").format(name=status.get("name", ""), workspace=status.get("workspace_id", ""), state=status["state"])]
    if status.get("error") or status.get("cause"):
        lines.append(_("Reason: {reason}").format(reason=status.get("error") or status.get("cause")))
    lines.append(_("Started again at sign-in: yes") if at_sign_in else _("Started again at sign-in: no"))
    return Result(data={"connected": connected, **status, "autostart": at_sign_in}, lines=lines, brief=status["state"],
                  table=Table(headers=[_("Agent"), _("Skills"), _("Names")], rows=rows, right=frozenset({1})) if rows else None)


async def disconnect_command(context: Context, args: argparse.Namespace) -> Result:
    root = root_of(context)
    status = await _stop(root)
    autostart.remove(context.home)
    (root / LAUNCH).unlink(missing_ok=True)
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



async def skills_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        answer = await client.get("/v1/local-agents")
    rows = answer.get("agents") if isinstance(answer, dict) else None
    if not isinstance(rows, list) or any(not isinstance(row, dict) or not isinstance(row.get("kind"), str)
                                         or not isinstance(row.get("skills"), list) for row in rows):
        raise CliError("invalid_response", _("Invalid agent list. No output was written."), UNAVAILABLE)
    agents = [agent for agent in rows if (args.all or agent.get("mine") is True) and (not args.kind or agent["kind"] == args.kind)]
    if args.output:
        dest = context.path(args.output)
        try:
            with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
                staged = Path(tmp) / "skills.json"
                staged.write_text(json.dumps({"agents": agents}, ensure_ascii=False) + "\n", encoding="utf-8")
                staged.chmod(0o600)
                staged.replace(dest)
        except OSError as error:
            raise CliError("write_failed", _("Cannot write {path}: {error}").format(path=dest, error=error), FAILED) from error
        return Result(data={"count": len(agents), "path": args.output}, brief=str(len(agents)),
                      lines=[_("Saved {count} agents to {path}").format(count=len(agents), path=args.output)])
    rows = [[LABELS.get(agent["kind"], agent["kind"]), agent["machine"]["name"], skill["name"], " ".join(skill.get("description", "").split())[:80]]
            for agent in agents for skill in agent.get("skills", [])]
    if not agents and args.kind:
        lines = [_("No matching {agent} is connected").format(agent=LABELS[args.kind])]
    elif not agents:
        lines = [_("No agent of yours is connected: on your own computer, run se agent connect")]
    else:
        lines = [ngettext("{count} agent connected, {skills} skills:", "{count} agents connected, {skills} skills:", len(agents))
                 .format(count=len(agents), skills=sum(len(agent.get("skills", [])) for agent in agents))]
    result = Result(data={"agents": agents}, brief=str(len(agents)), lines=lines,
                    table=Table(headers=[_("Agent"), _("Computer"), _("Skill"), _("Description")], rows=rows) if rows else None)
    open_skills(context, result)
    return result

"""Start and stop a per-model connector independently of evaluation and evolution."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import subprocess
import tarfile
import time
from pathlib import Path
from urllib.parse import urlsplit

from ..context import Context
from ..errors import AUTH, REFUSED, UNAVAILABLE, CliError, invalid_input, usage
from ..i18n import _
from ..output import Result, Table
from ..workers import check_pid, worker_command
from . import positive


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    root = subcommands.add_parser("bridge", parents=[common], help=_("manage bridges to models on this computer, for cloud OpenCode runs and evolutions to reuse"), description=_(
        "A bridge connects a model on this computer to the cloud. se bridge list asks the cloud which bridged models are online in the workspace "
        "(from any computer); se bridge status and stop look only at the bridges started on this computer."))
    commands = root.add_subparsers(dest="action", metavar=_("<action>"), required=True)
    start = commands.add_parser("start", parents=[common], help=_("start a standalone bridge on this computer"))
    start.add_argument("--model", required=True, help=_("the model id the local server or the provider actually accepts"))
    start.add_argument("--base-url", required=True, help=_("the OpenAI-compatible base URL, e.g. http://127.0.0.1:11434/v1; used only on this computer"))
    start.add_argument("--api-key-env", help=_("the environment variable that holds the provider's API key; the key goes only to that model service"))
    start.add_argument("--member-key-env", help=_("an environment variable that holds a member API key of this account, so the web console and the hosted agent can use this bridge too"))
    start.add_argument("--concurrency", type=positive, default=1, help=_("the most model requests this bridge handles at once; default 1"))
    start.set_defaults(handler=start_command)
    listing = commands.add_parser("list", parents=[common], help=_("in the cloud: the bridged models online in the current workspace, from any computer, that this key can reuse"))
    listing.set_defaults(handler=list_command)
    for verb, help_text in (("status", _("on this computer: the bridges started here and their state")), ("stop", _("on this computer: stop a bridge started here"))):
        cmd = commands.add_parser(verb, parents=[common], help=help_text)
        cmd.add_argument("--model", required=verb == "stop")
        cmd.set_defaults(handler=status_command)


async def list_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        result = await client.get("/v1/models/bridges")
    rows = [[row["id"], row["model"]] for row in result["models"]]
    if not rows:
        return Result(data=result, lines=[_("No bridged models are online in this workspace")], brief="0")
    table = Table(headers=[_("Online in the workspace (-m)"), _("Model")], rows=rows)
    return Result(data=result, table=table, brief=str(len(rows)))


def check_config(name: str, read) -> None:
    """Do not transport provider settings in an OpenCode candidate."""
    filename = Path(name).name.casefold()
    if filename in ("auth.json", ".env", "credentials.json") or filename.startswith(".env."):
        raise invalid_input(_("{name} is a credentials file: remove it from the harness").format(name=name))
    if filename in ("opencode.json", "opencode.jsonc") and re.search(rb'"(?:api[_-]?key|base[_-]?url|authorization)"\s*:', read(), re.IGNORECASE):
        raise invalid_input(_("{name} sets a model address or credentials: remove them, and set the model up on this computer with se bridge").format(name=name))


def check_archive(package: Path) -> None:
    try:
        with tarfile.open(package, mode="r:gz") as archive:
            for item in archive:
                if item.isfile():
                    def read(item=item):
                        if item.size > 8 << 20:
                            raise invalid_input(_("an OpenCode config file is too large to check for credentials"))
                        with archive.extractfile(item) as stream:
                            return stream.read()
                    check_config(item.name, read)
    except (tarfile.TarError, OSError, EOFError) as error:
        raise invalid_input(_("cannot check the OpenCode harness package for credentials")) from error


def _directory(context: Context, model: str) -> Path:
    return context.settings.path.parent / "bridges" / hashlib.sha256(model.encode()).hexdigest()


def _status(root: Path) -> dict | None:
    try:
        status = json.loads((root / "status.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    if status["state"] not in ("stopped", "failed"):
        try:
            check_pid(status["pid"])
        except ProcessLookupError:
            status.update(state="failed", error="bridge_process_exited")
    return status


def _endpoint(value: str) -> str:
    try:
        url = urlsplit(value)
        _port = url.port
    except ValueError:
        raise invalid_input(_("the model service address is not a valid URL")) from None
    if (not url.hostname or url.username is not None or url.password is not None or url.query or url.fragment
            or "\\" in value or any(c.isspace() for c in value)
            or not (url.scheme == "https" or (url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1", "::1")))):
        raise invalid_input(_("use an HTTPS address with no credentials, query or fragment; a loopback address may use HTTP"))
    return value.rstrip("/")


def _credential(context: Context, name: str | None) -> str | None:
    if not name:
        return None
    if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", name):
        raise invalid_input(_("give the name of the environment variable that holds the API key"))
    secret = context.environ.get(name)
    if not secret or any(c.isspace() for c in secret):
        raise CliError("missing_credential", _("the API key environment variable is empty or has whitespace in it"), AUTH)
    context.out.secrets.append(secret)
    return secret


async def start_command(context: Context, args: argparse.Namespace) -> Result:
    if args.model.startswith("bridge/") or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:~-]{0,127}(?:/[A-Za-z0-9][A-Za-z0-9_.:~-]{0,127}){0,3}", args.model) or len(args.model) > 200:
        raise invalid_input(_("--model must be the real model id, with no address and no bridge/ prefix"))
    if context.environ.get("SE_SESSION_ID"):
        raise usage(_("start the bridge in a terminal on the computer that serves the model"))
    settings = context.settings
    api = settings.services.get("eval") or settings.api
    member = _credential(context, args.member_key_env)
    credential = settings.key or member
    if not api or not credential:
        raise CliError("not_configured", _("run se login first, or set SE_API and SE_KEY"), AUTH)
    config = {"api": _endpoint(api), "credential": credential, "model": args.model,
              "base_url": _endpoint(args.base_url), "concurrency": args.concurrency,
              "workspace": context.environ.get("SE_WORKSPACE_ID"), "member_key": member if member != credential else None,
              "provider_key": _credential(context, args.api_key_env)}
    if config["provider_key"] and config["provider_key"] in (config["credential"], config["member_key"]):
        raise invalid_input(_("the provider's API key must not be one of your SuperEvolve keys"))
    root = _directory(context, args.model)
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    with (root / "launch.lock").open("a") as lock:
        if os.name == "posix":
            import fcntl
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise CliError("bridge_starting", _("a bridge for this model is already starting"), REFUSED) from exc
        return await asyncio.to_thread(_start, root, config)


def _start(root: Path, config: dict) -> Result:
    # Only the owning worker consumes its stop request. Never signal a PID read from disk.
    current = _status(root)
    if current and current["state"] not in ("failed", "stopped"):
        raise CliError("bridge_already_running", _("a bridge for this model is already running: see it with se bridge status, or stop it with se bridge stop"), REFUSED)
    (root / "stop").unlink(missing_ok=True)
    (root / "status.json").unlink(missing_ok=True)
    config["directory"] = str(root)
    # The private pipe carries settings once. Neither provider key nor URL is in the background command.
    environment = {k: v for k, v in os.environ.items() if k.upper() in {
        "PATH", "HOME", "TMPDIR", "TEMP", "TMP", "SYSTEMROOT", "SSL_CERT_FILE", "SSL_CERT_DIR",
        "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY",
    }}
    proc = subprocess.Popen(worker_command("bridge"), env=environment,
                            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            start_new_session=True, cwd=root)
    try:
        assert proc.stdin is not None
        proc.stdin.write(json.dumps(config).encode())
        proc.stdin.close()
        for _attempt in range(160):
            status = _status(root)
            if status and status.get("pid") == proc.pid:
                if status["state"] == "online":
                    name = "bridge/" + config["model"]
                    return Result(data={**status, "id": name},
                                  lines=[_("Connected {name} in workspace {workspace}").format(name=name, workspace=status["workspace_id"]),
                                         _("The web console may use it too") if status["web"] else _("Only the key that started this bridge can use it"),
                                         _("Cloud OpenCode sends only the agent's model requests to this computer. Run se bridge stop --model {model} to stop it.").format(model=config["model"])],
                                  brief=name)
                if status["state"] == "failed":
                    raise CliError(status["error"], _("the bridge was refused or failed to start: check the key and the workspace"), REFUSED)
            if proc.poll() is not None:
                break
            time.sleep(0.1)
        raise CliError("bridge_unavailable", _("could not reach the eval service; the bridge was not started"), UNAVAILABLE)
    except BaseException as original:
        if proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired) as cleanup:
                original.add_note(f"bridge cleanup: {type(cleanup).__name__}")
        raise


async def status_command(context: Context, args: argparse.Namespace) -> Result:
    base = context.settings.path.parent / "bridges"
    roots = [_directory(context, args.model)] if args.model else [f.parent for f in base.glob("*/status.json")]
    rows = []
    for root in roots:
        status = _status(root)
        if status is None:
            continue
        if args.action == "stop" and status["state"] not in ("failed", "stopped"):
            (root / "stop").touch(mode=0o600)
            for _attempt in range(80):
                await asyncio.sleep(0.1)
                status = _status(root)
                if not status or status["state"] in ("stopped", "failed"):
                    break
            else:
                raise CliError("bridge_stop_timeout", _("the bridge did not confirm that it stopped: check se bridge status again"), UNAVAILABLE)
        if status:
            rows.append(status)
    if not rows:
        return Result(data={"bridges": rows}, lines=[_("No bridges on this computer")], brief="0")
    table = Table(headers=[_("Bridge on this computer"), _("State"), _("Workspace"), _("Error")],
                  rows=[[r["model"], r["state"], r.get("workspace_id", ""), r.get("error", "")] for r in rows])
    return Result(data={"bridges": rows}, table=table, brief=str(len(rows)))

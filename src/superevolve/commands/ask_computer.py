"""se eval run in a conversation in the cloud, with an agent of the person's own computer: that computer is
asked to run it (asked_runs.py), and what its agent answered is in the workspace's table when it is done."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from superevolve_sdk import ApiConnectionError, ApiError

from ..context import Context
from ..errors import FAILED, REFUSED, CliError, invalid_input, usage
from ..i18n import _
from ..local_agents import read_skill

AGENTS = {"claude": "claude-code", "codex": "codex"}
LOOK_SECONDS = 3.0
# What the service takes of a skill that goes with the request.
FILES, CHARACTERS = 100, 256 * 1024
# How long the command waits for the person to allow their computer: the request itself waits on.
ALLOW_SECONDS = 300.0


def can_ask(args: argparse.Namespace) -> bool:
    return args.model_source == "own" and args.harness in AGENTS


def _computer(listed: list[dict[str, Any]], args: argparse.Namespace, carried: Mapping[str, Any]) -> dict[str, Any]:
    """The most recently connected of the person's computers that has the agent, and the skill when one is named."""
    connect = _("Ask the person to connect it: the console shows how, or they run se agent connect there")
    mine = [one for one in listed if one.get("mine") is True]
    if not mine:
        raise CliError("computer_offline", _("None of the person's computers is connected. {connect}").format(connect=connect), REFUSED)
    having = [one for one in mine if one["kind"] == AGENTS[args.harness]]
    if not having:
        raise CliError("computer_offline", _("No connected computer of theirs has {harness}. {connect}").format(harness=args.harness, connect=connect), REFUSED)
    if args.skill and not carried:
        having = [one for one in having if any(skill["name"] == args.skill for skill in one["skills"])]
        if not having:
            raise CliError("skill_not_there", _("{harness} on their computer has no skill named {skill}: se agent skills --json lists what it reads").format(harness=args.harness, skill=args.skill), REFUSED)
    if carried and any(skill["name"] == carried["skill"] for skill in having[0]["skills"]):
        raise CliError("skill_name_taken", _("{harness} on their computer has a skill named {skill} installed and would read that one. Give the new version another name in its SKILL.md, such as {skill}-2, then run this again").format(
            harness=args.harness, skill=carried["skill"]), REFUSED)
    return having[0]["machine"]


def carried_skill(cwd: Path, given: str | None) -> dict[str, Any]:
    """A skill given as a directory of this conversation goes with the request: the computer does not have it."""
    folder = (cwd / Path(given).expanduser()).resolve() if given else cwd
    if not given or not (folder / "SKILL.md").is_file():
        return {}
    name = (read_skill(folder) or {}).get("name") or folder.name
    if not re.fullmatch(r"[A-Za-z0-9][\w.-]*", name):
        raise invalid_input(_("A skill's name has only letters, digits, dots and hyphens: {name}").format(name=name))
    files: dict[str, str] = {}
    for path in sorted(folder.rglob("*")):
        inside = path.relative_to(folder)
        if any(part.startswith(".") or part in ("__pycache__", "node_modules") for part in inside.parts) or path.is_symlink() or not path.is_file():
            continue
        try:
            files[inside.as_posix()] = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            raise invalid_input(_("The skill has a file that is not text, which cannot be sent to a computer: {file}").format(file=inside.as_posix())) from error
    if len(files) > FILES or sum(len(path) + len(text) for path, text in files.items()) > CHARACTERS:
        raise invalid_input(_("The skill is too large to send to a computer: up to {files} files and {size} KB").format(files=FILES, size=CHARACTERS // 1024))
    return {"skill": name, "skill_files": files, "skill_digest": hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()}


async def ask_computer(context: Context, args: argparse.Namespace, task: str, chosen: list[str] | None) -> dict[str, Any]:
    """Asks, waits, and returns the run once it is done. The same command again goes on waiting for the same run."""
    if args.ak or args.concurrency:
        raise usage(_("{flags} cannot be used with this harness and model source").format(flags="--ak, --concurrency"))
    carried = carried_skill(context.cwd, args.skill)
    wanted = {"table": task, "harness": args.harness, **({"model": args.model} if args.model else {}), **({"skill": args.skill} if args.skill else {}), **({"tasks": chosen} if chosen else {}), **carried}
    known = {key: value for key, value in wanted.items() if key != "skill_files"}
    async with context.client() as client:
        machine = _computer((await client.get("/v1/local-agents"))["agents"], args, carried)
        runs = (await client.get("/v1/local-agents/runs"))["runs"]
        run = next((one for one in runs if one["machine_id"] == machine["id"] and one["state"] in ("asking", "waiting", "running") and {key: one[key] for key in ("table", "harness", "model", "skill", "skill_digest", "tasks") if key in one} == known), None)
        if run is None:
            run = await client.post("/v1/local-agents/machines/{machine_id}/runs", path={"machine_id": machine["id"]}, json=wanted)
        told, waited, missed = "", 0.0, 0
        while run["state"] in ("asking", "waiting", "running"):
            if run["state"] == "asking" and waited >= ALLOW_SECONDS:
                raise CliError("permission_needed", _("{computer} waits for its owner to allow it: they press Allow in this conversation. Then run the same command again").format(computer=machine["name"]), REFUSED,
                               extra={"run_id": run["id"], "computer": machine["name"]})
            now = {"asking": _("Waiting for the person to allow evaluations on {computer}"), "waiting": _("{computer} is about to begin"), "running": _("{computer} is answering")}[run["state"]].format(computer=machine["name"])
            now += f": {run['note']}" if run.get("note") else ""
            if now != told:
                context.out.progress(now)
                told = now
            await asyncio.sleep(LOOK_SECONDS)
            waited += LOOK_SECONDS
            try:
                run, missed = await client.get("/v1/local-agents/runs/{run_id}", path={"run_id": run["id"]}), 0
            except (ApiError, ApiConnectionError) as error:
                missed += 1
                if missed > 20 or isinstance(error, ApiError) and not error.retryable:
                    raise
    if run["state"] == "done":
        return {**run, "computer": machine["name"]}
    why = {"computer_lost": _("the computer went offline"), "expired": _("it did not begin in time")}.get(run.get("reason", ""), run.get("note") or "")
    if run["state"] == "refused":
        raise CliError("permission_refused", _("The person did not allow evaluations on {computer}").format(computer=machine["name"]), REFUSED)
    raise CliError("computer_run_failed", _("The evaluation on {computer} did not finish: {reason}").format(computer=machine["name"], reason=why), FAILED, extra={"run_id": run["id"]})

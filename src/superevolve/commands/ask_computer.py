"""se eval run in a conversation in the cloud, with an agent of the person's own computer: that computer is
asked to run it (asked_runs.py), and what its agent answered is in the workspace's table when it is done."""

from __future__ import annotations

import argparse
import asyncio
from typing import Any

from superevolve_sdk import ApiConnectionError, ApiError

from ..context import Context
from ..errors import FAILED, REFUSED, CliError, usage
from ..i18n import _

AGENTS = {"claude": "claude-code", "codex": "codex"}
LOOK_SECONDS = 3.0
# How long the command waits for the person to allow their computer: the request itself waits on.
ALLOW_SECONDS = 300.0


def can_ask(args: argparse.Namespace) -> bool:
    return args.model_source == "own" and args.harness in AGENTS


def _computer(listed: list[dict[str, Any]], args: argparse.Namespace) -> dict[str, Any]:
    """The most recently connected of the person's computers that has the agent, and the skill when one is named."""
    connect = _("Ask the person to connect it: the console shows how, or they run se agent connect there")
    mine = [one for one in listed if one.get("mine") is True]
    if not mine:
        raise CliError("computer_offline", _("None of the person's computers is connected. {connect}").format(connect=connect), REFUSED)
    having = [one for one in mine if one["kind"] == AGENTS[args.harness]]
    if not having:
        raise CliError("computer_offline", _("No connected computer of theirs has {harness}. {connect}").format(harness=args.harness, connect=connect), REFUSED)
    if args.skill:
        having = [one for one in having if any(skill["name"] == args.skill for skill in one["skills"])]
        if not having:
            raise CliError("skill_not_there", _("{harness} on their computer has no skill named {skill}: se agent skills --json lists what it reads").format(harness=args.harness, skill=args.skill), REFUSED)
    return having[0]["machine"]


async def ask_computer(context: Context, args: argparse.Namespace, task: str, chosen: list[str] | None) -> dict[str, Any]:
    """Asks, waits, and returns the run once it is done. The same command again goes on waiting for the same run."""
    if args.ak or args.concurrency:
        raise usage(_("{flags} cannot be used with this harness and model source").format(flags="--ak, --concurrency"))
    wanted = {"table": task, "harness": args.harness, **({"model": args.model} if args.model else {}), **({"skill": args.skill} if args.skill else {}), **({"tasks": chosen} if chosen else {})}
    async with context.client() as client:
        machine = _computer((await client.get("/v1/local-agents"))["agents"], args)
        runs = (await client.get("/v1/local-agents/runs"))["runs"]
        run = next((one for one in runs if one["machine_id"] == machine["id"] and one["state"] in ("asking", "waiting", "running") and {key: one[key] for key in ("table", "harness", "model", "skill", "tasks") if key in one} == wanted), None)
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

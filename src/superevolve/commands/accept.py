"""se evolve accept submit|show|list|approve|reject|download: putting a new version beside the version in
use on the held-out split (test) before it replaces it.

A key (an account key, or a member sandbox's key) may submit, reject and withdraw: none of
them changes the active version. Approval and rollback require an account key with
approves_versions. The service refuses every other key, including a sandbox's, with
`member_key_required`; `se` then prints the service's message and the console page where a member
approves, and stops there. Switching back to an older version is `se evolve activate`, under the
same rule."""

from __future__ import annotations

import argparse

from superevolve_sdk import (
    ApiError,
    Client,
    download_accepted_bundle,
    models,
    wait_for_acceptance,
)

from .. import text
from ..context import Context
from ..errors import FAILED, from_api, invalid_input, while_waiting
from ..i18n import _
from ..output import Result, Table
from .accept_install import register as register_install
from .delegate import post_once


def states() -> dict[str, str]:
    return {"evaluating": _("the new and active versions each run once on the held-out split"), "pending": _("waiting for approval"),
            "approved": _("the new version is in use"), "rejected": _("the new version was turned down"), "failed": _("the evaluation failed")}


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    accept = subcommands.add_parser("accept", parents=[common], help=_(
        "accept a new version: score it against the active version on the held-out test split, and put it in use once approved")).add_subparsers(
        dest="action", metavar=_("<action>"), required=True)
    submit = accept.add_parser("submit", parents=[common], help=_(
        "submit a new version for acceptance: the new and active versions are each evaluated once on the held-out test split"))
    submit.add_argument("scenario_id")
    submit.add_argument("--request-id", help=_("the id to reuse when retrying the same request, even from another device"))
    submit.add_argument("--snapshot", help=_("the version to accept; defaults to the latest"))
    submit.add_argument("--wait", action="store_true", help=_(
        "wait until both evaluations end; by default, return once it is submitted"))
    submit.set_defaults(handler=submit_command)
    show = accept.add_parser("show", parents=[common], help=_("show an acceptance: both versions' scores on test and the delta"))
    show.add_argument("acceptance_id")
    show.add_argument("--watch", action="store_true", help=_("keep refreshing until the evaluations end; exits 1 when they fail or the version is rejected"))
    show.set_defaults(handler=show_command)
    listing = accept.add_parser("list", parents=[common], help=_("list a scenario's acceptances, newest first"))
    listing.add_argument("scenario_id")
    listing.set_defaults(handler=list_command)
    approve = accept.add_parser("approve", parents=[common], help=_("approve and put the new version in use: needs an account API key with version approval turned on"))
    approve.add_argument("acceptance_id")
    approve.add_argument("--note", help=_("a note on the approval"))
    approve.set_defaults(handler=approve_command)
    reject = accept.add_parser("reject", parents=[common], help=_("reject, or withdraw one still evaluating"))
    reject.add_argument("acceptance_id")
    reject.add_argument("--note", required=True, help=_("why it is rejected"))
    reject.set_defaults(handler=reject_command)
    download = accept.add_parser("download", parents=[common], help=_("download an approved new version's candidate bundle and check its sha256"))
    download.add_argument("acceptance_id")
    download.add_argument("-o", "--output", help=_("the file to write; defaults to ./<acceptance id>.tar.gz"))
    download.set_defaults(handler=download_command)
    register_install(accept, common)


def key_refused(context: Context, error: ApiError, path: str, act: str) -> Exception:
    """A refusal of approving or switching versions, with the console page where a member does it
    when the key cannot approve or activate versions (`member_key_required`). `act` is what was
    refused, as the hint says it."""
    if error.code != "member_key_required":
        return from_api(error)
    console = context.settings.console
    url = f"{console}{path}" if console else None
    where = url or _("{path} (no console address is set: set SE_CONSOLE to the website's address)").format(path=path)
    hint = _("this key has no permission to approve versions, so it cannot {act}. Do it in the console ({where}), "
             "or here with an account API key that has version approval turned on.").format(act=act, where=where)
    return from_api(error, hint=hint, console_path=path, console_url=url)


def lines_of(acceptance: models.Acceptance) -> list[str]:
    scope = (_("  Scenario {scenario}, compared on the whole train split, without held-out validation") if acceptance.mode == "train_only"
             else _("  Scenario {scenario}, accepted on the held-out test split"))
    lines = [_("Acceptance {id}  {state} ({label})").format(id=acceptance.acceptance_id, state=acceptance.state, label=states().get(acceptance.state, acceptance.state)),
             scope.format(scenario=acceptance.scenario_id),
             _("  New version     {snapshot}  {score}").format(snapshot=acceptance.candidate.snapshot_id, score=text.score(acceptance.candidate.score)),
             _("  Active version  {snapshot}  {score}").format(snapshot=acceptance.current.snapshot_id, score=text.score(acceptance.current.score)),
             _("  Delta           {delta}").format(delta=text.delta(acceptance.delta))]
    lines.extend(text.judge_lines(acceptance.judge_model))
    if isinstance(acceptance.error, str):
        lines.append(_("  Why it failed: {error}").format(error=acceptance.error))
    if isinstance(acceptance.decided_by, str):
        lines.append(_("  Decided by {who} at {when}").format(who=acceptance.decided_by, when=text.when(acceptance.decided_at)))
    if isinstance(acceptance.note, str):
        lines.append(_("  Note: {note}").format(note=acceptance.note))
    if acceptance.harness_save is not None:
        lines.append(_("  Agent: {state}").format(state=saved_as(acceptance.harness_save)))
    return lines


# A scenario started from a named agent: once approved, molt saves this version as the agent's
# next version (molt sets the state; one not recognized is shown as it is).
def saved_as(save: models.AcceptanceHarnessSaveType1) -> str:
    code = save.code if isinstance(save.code, str) else None
    if save.state == "saved":
        return _("saved as version {version}").format(version=save.version)
    if save.state == "pending":
        return _("being saved (the last try failed for now: {code}; it is retried automatically)").format(code=code) if code else _("being saved")
    if save.state == "failed":
        return _("not saved ({code})").format(code=code)
    return save.state


def shown(acceptance: models.Acceptance, exit_code: int = 0) -> Result:
    return Result(data={"acceptance": acceptance.to_dict()}, lines=lines_of(acceptance), brief=acceptance.state, exit_code=exit_code)


async def _read(client: Client, acceptance_id: str) -> models.Acceptance:
    return await client.get("/v1/acceptances/{acceptance_id}", engine="molt", path={"acceptance_id": acceptance_id}, model=models.Acceptance)


async def submit_command(context: Context, args: argparse.Namespace) -> Result:
    body = {"snapshot_id": args.snapshot} if args.snapshot is not None else {}
    async with context.client() as client:
        acceptance = await post_once(
            context, client, "/v1/scenarios/{scenario_id}/acceptances", args.request_id,
            path={"scenario_id": args.scenario_id},
            json=body,
            model=models.Acceptance,
        )
        if args.wait:
            return await _watch(context, client, acceptance.acceptance_id)
    result = shown(acceptance)
    result.lines.append(_("Wait for both evaluations: se evolve accept show {id} --watch").format(id=acceptance.acceptance_id))
    return result


async def _watch(context: Context, client: Client, acceptance_id: str) -> Result:
    context.out.progress(_("Waiting for both versions of acceptance {id} to finish on the held-out split…").format(id=acceptance_id))
    resume = f"se evolve accept show {acceptance_id} --watch"
    hint = _("acceptance {id} goes on evaluating in the cloud; this computer stopped waiting before it ended. Wait again: {resume}").format(
        id=acceptance_id, resume=resume)
    with while_waiting(hint, acceptance_id=acceptance_id, resume=[resume]):
        acceptance = await wait_for_acceptance(client, acceptance_id, interval=context.poll, patience=context.patience)
    return shown(acceptance, FAILED if acceptance.state in ("failed", "rejected") else 0)


async def show_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        if args.watch:
            return await _watch(context, client, args.acceptance_id)
        return shown(await _read(client, args.acceptance_id))


async def list_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        listed = await client.get("/v1/scenarios/{scenario_id}/acceptances", engine="molt", path={"scenario_id": args.scenario_id}, model=models.ListAcceptancesResponse200)
    brief = " ".join(item.acceptance_id for item in listed.acceptances)
    if not listed.acceptances:
        return Result(data=listed.to_dict(), lines=[_("This scenario has no acceptances yet")], brief=brief)
    rows = [[item.acceptance_id, item.state, item.candidate.snapshot_id, text.score(item.candidate.score), item.current.snapshot_id, text.score(item.current.score),
             text.delta(item.delta), text.when(item.submitted_at)] for item in listed.acceptances]
    table = Table(headers=[_("Acceptance"), _("State"), _("New version"), _("Score"), _("Active version"), _("Score"), _("Delta"), _("Submitted")],
                  rows=rows, right=frozenset({3, 5, 6}))
    return Result(data=listed.to_dict(), table=table, brief=brief)


async def approve_command(context: Context, args: argparse.Namespace) -> Result:
    route = "/v1/acceptances/{acceptance_id}/approve"
    async with context.client() as client:
        current = await _read(client, args.acceptance_id)
        try:
            decided = await client.post(route, engine="molt", path={"acceptance_id": args.acceptance_id}, json={"note": args.note} if args.note else {}, model=models.Acceptance)
        except ApiError as error:
            raise key_refused(context, error, f"/console/evolve/{current.scenario_id}/acceptances/{args.acceptance_id}", _("approve")) from error
    return shown(decided)


async def reject_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        decided = await client.post("/v1/acceptances/{acceptance_id}/reject", engine="molt", path={"acceptance_id": args.acceptance_id}, json={"note": args.note}, model=models.Acceptance)
    return shown(decided)


async def download_command(context: Context, args: argparse.Namespace) -> Result:
    out = context.path(args.output or f"{args.acceptance_id}.tar.gz")
    if out.is_dir() or not out.parent.is_dir():
        raise invalid_input(_("cannot write {path}: it is a directory, or its directory does not exist").format(path=out))
    async with context.client() as client:
        digest = await download_accepted_bundle(client, args.acceptance_id, out)
    return Result(data={"acceptance_id": args.acceptance_id, "file": str(out), "sha256": digest, "size": out.stat().st_size},
                  lines=[_("Downloaded the new version's candidate bundle to {path} ({size}, sha256 {digest}, matching the service's)").format(
                      path=out, size=text.size(out.stat().st_size), digest=digest)], brief=str(out))

"""Select a workspace per invocation. A listing or creation never mutates another command."""

from __future__ import annotations

import argparse

from superevolve_sdk import models

from ..context import Context
from ..i18n import _
from ..output import Result, Table


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    area = subcommands.add_parser("workspace", parents=[common], help=_("list or create workspaces in your account"))
    actions = area.add_subparsers(dest="action", metavar=_("<action>"), required=True)
    actions.add_parser("list", parents=[common], help=_("list the workspaces and which one is the default")).set_defaults(handler=list_command)
    create = actions.add_parser("create", parents=[common], help=_("create a workspace; it shares the account's members and balance"))
    create.add_argument("name")
    create.set_defaults(handler=create_command)


async def list_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        result = await client.get("/v1/workspaces", model=models.ListWorkspacesResponse200)
    rows = [[w.workspace_id, w.name, _("default") if w.is_default else ""] for w in result.workspaces]
    table = Table(headers=[_("Workspace"), _("Name"), ""], rows=rows)
    return Result(data=result.to_dict(), table=table, brief=" ".join(w.workspace_id for w in result.workspaces))


async def create_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        made = await client.post("/v1/workspaces", json={"name": args.name}, model=models.Workspace)
    return Result(data=made.to_dict(), lines=[f"{made.workspace_id}  {made.name}"], brief=made.workspace_id)

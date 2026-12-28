"""Discover, invoke and recover workspace tools. Only the platform holds provider credentials."""

from __future__ import annotations

import argparse
import json
import re
import shlex
from decimal import Decimal

from superevolve_sdk import ApiConnectionError, ApiError, models

from ..context import Context
from ..errors import FAILED, invalid_input, unanswered
from ..i18n import _
from ..output import Result, Table
from .delegate import delivery


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    area = subcommands.add_parser("tool", parents=[common], help=_("find and call the workspace's tools; a call that succeeds costs its price in credits, and a result lost to a dropped connection can be recovered"))
    actions = area.add_subparsers(dest="action", required=True)
    listing = actions.add_parser("list", parents=[common], help=_("find tools by name and description, with their price and the most one call can cost"))
    listing.add_argument("keyword", nargs="?", help=_("a word in the name or the description"))
    listing.add_argument("--offset", type=int, default=0, help=_("continue from the next_offset the previous page returned"))
    listing.set_defaults(handler=catalog_command)
    show = actions.add_parser("show", parents=[common], help=_("show what a tool does, its input and its price"))
    show.add_argument("name")
    show.set_defaults(handler=catalog_command)
    for command, label in (
        ("search", _("search public web pages")),
        ("read", _("read a public web page")),
        ("call", _("call a tool by its name in the catalog; takes only registered tools and JSON input")),
    ):
        parser = actions.add_parser(command, parents=[common], help=label)
        if command == "call":
            parser.add_argument("name")
            parser.add_argument("--input", required=True, help=_("a JSON object in the tool's input format; write - to read it from stdin"))
        else:
            parser.add_argument("query" if command == "search" else "url")
        if command == "search":
            parser.add_argument("--site", help=_("search this site alone: its full host, as in www.gov.cn"))
        parser.add_argument("--purpose", required=True, help=_("what the call is for; never hand private data or API keys to an outside service"))
        parser.add_argument("--request-id", help=_("this request's id; running the same command again after a dropped connection reuses it"))
        parser.set_defaults(handler=call_command)
    recover = actions.add_parser("recover", parents=[common], help=_("recover the receipt of a call lost to a dropped connection, by tool name and request id; makes no new call"))
    recover.add_argument("name")
    recover.add_argument("request_id")
    recover.set_defaults(handler=recover_command)
    for name, handler, label in (
        ("status", status_command, _("show a call's state and charge")),
        ("result", result_command, _("read a call's result again, until it expires")),
    ):
        parser = actions.add_parser(name, parents=[common], help=label)
        parser.add_argument("call_id")
        parser.set_defaults(handler=handler)


def _credits(micro: int) -> str:
    return _("{amount} credits").format(amount=f"{Decimal(micro).scaleb(-6):f}")


async def catalog_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        if args.action == "show":
            tool = await client.get("/v1/tools/{name}", path={"name": _name(args.name)}, model=models.ToolDetails)
            data = tool.to_dict()
            return Result(data=data, lines=[
                f"{tool.platform} {tool.title}  {tool.name}  {tool.description}",
                _("{price} per call, at most {cap} for one call").format(price=_credits(tool.price_micro_credits), cap=_credits(tool.max_charge_micro_credits)),
                json.dumps({k: data[k] for k in ("input_schema", "example_input", "output", "limits", "related", "last_call") if k in data},
                           ensure_ascii=False, indent=2),
            ], brief=tool.name)
        if args.offset < 0:
            raise invalid_input(_("--offset must be 0 or more"))
        catalog = await client.get("/v1/tools", query={"q": args.keyword, "offset": args.offset}, model=models.ToolCatalog)
    rows = [[tool.name, f"{tool.platform} {tool.title}".strip(), _credits(tool.price_micro_credits), tool.description] for tool in catalog.tools]
    notes = [] if catalog.next_offset is None else [_("{total} in all; add --offset {offset} to see more").format(total=catalog.total, offset=catalog.next_offset)]
    table = Table(headers=[_("Name"), _("Title"), _("Per call"), _("Description")], rows=rows, right=frozenset({2}), notes=notes) if rows else None
    lines = [] if rows else [_("No matching tools."), *notes]
    return Result(data=catalog.to_dict(), lines=lines, table=table, brief=" ".join(tool.name for tool in catalog.tools))


def _view(result: models.ToolCall) -> Result:
    lines = [f"{result.call_id}  {result.state}"]
    if result.charged_micro_credits is not None:
        lines.append(_("Charged {amount}").format(amount=_credits(result.charged_micro_credits)))
    if result.error_code is not None:
        lines.append(_("Call error: {code}").format(code=result.error_code))
    if result.result is not None:
        lines.extend(json.dumps(record, ensure_ascii=False) for record in result.result.to_dict()["records"])
    return Result(data=result.to_dict(), lines=lines, brief=result.call_id,
                  exit_code=FAILED if result.state in ("failed", "outcome_unknown") else 0)


def _name(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", value):
        raise invalid_input(_("not a tool name: use a name from se tool list"))
    return value


def _input(context: Context, args: argparse.Namespace) -> tuple[str, dict]:
    if args.action == "search":
        return "bocha.search-web", {"query": args.query, **({"include": args.site} if args.site else {})}
    if args.action == "read":
        return "web.fetch", {"url": args.url}
    try:
        values = json.loads(context.stdin.read() if args.input == "-" else args.input)
    except ValueError as error:
        raise invalid_input(_("--input must be a JSON object")) from error
    if not isinstance(values, dict):
        raise invalid_input(_("--input must be a JSON object"))
    return _name(args.name), values


async def call_command(context: Context, args: argparse.Namespace) -> Result:
    name, values = _input(context, args)
    body = {"input": values, "purpose": args.purpose}
    async with context.client() as client:
        with delivery(context, "platform", [name, body], args.request_id, flag="--request-id") as key:
            try:
                result = await client.post("/v1/tools/{name}", path={"name": name}, model=models.ToolCall,
                                           json={**body, "idempotency_key": key})
            except (ApiConnectionError, ApiError) as error:
                raise unanswered(error, _("no receipt came back: look it up with se tool recover {name} {key}, or run the same command again").format(name=name, key=shlex.quote(key)),
                                 idempotency_key=key, tool=name) from error
            return _view(result)


async def recover_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        return _view(await client.get("/v1/tools/{name}/requests/{request_id}", model=models.ToolCall,
                                      path={"name": _name(args.name), "request_id": args.request_id}))


async def status_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        return _view(await client.get("/v1/tools/calls/{call_id}", model=models.ToolCall, path={"call_id": args.call_id}))


async def result_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        result = await client.get("/v1/tools/calls/{call_id}/result", model=models.ToolResult, path={"call_id": args.call_id})
    data = result.to_dict()
    return Result(data=data, lines=[json.dumps(record, ensure_ascii=False) for record in data["records"]], brief=result.call_id)

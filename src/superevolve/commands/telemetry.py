"""se telemetry: whether se reports the commands it runs (telemetry.py says what it sends), on and off."""

from __future__ import annotations

import argparse

from .. import telemetry
from ..config import CONFIG_FILE, read_config, write_config
from ..context import Context
from ..i18n import _
from ..output import Result


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    area = subcommands.add_parser("telemetry", parents=[common], help=_("see or change whether se reports the commands it runs"), description=_(
        "se reports each command's name, how it ended, how long it took and the services it called, with the agent it ran under and the version of se. "
        "It never reports arguments, paths, files, output or conversations."))
    actions = area.add_subparsers(dest="action", metavar=_("<action>"), required=True)
    actions.add_parser("status", parents=[common], help=_("show whether se reports")).set_defaults(handler=status_command)
    actions.add_parser("on", parents=[common], help=_("report the commands se runs")).set_defaults(handler=on_command)
    actions.add_parser("off", parents=[common], help=_("report nothing, and drop what was not sent yet")).set_defaults(handler=off_command)


def _state(context: Context) -> Result:
    file = read_config(context.home / CONFIG_FILE)
    by = telemetry.switched_off(context.environ, file)
    if by is None:
        line = _("se reports the commands it runs. Run se telemetry off to stop it")
    elif by == "config":
        line = _("se reports nothing. Run se telemetry on to report")
    else:
        line = _("se reports nothing: {variable} turns it off").format(variable=by)
    return Result(data={"enabled": by is None, **({"disabled_by": by} if by else {})}, lines=[line], brief="on" if by is None else "off")


async def status_command(context: Context, args: argparse.Namespace) -> Result:
    return _state(context)


async def on_command(context: Context, args: argparse.Namespace) -> Result:
    path = context.home / CONFIG_FILE
    file = read_config(path)
    if "telemetry" in file:
        write_config(path, {name: value for name, value in file.items() if name != "telemetry"})
    return _state(context)


async def off_command(context: Context, args: argparse.Namespace) -> Result:
    path = context.home / CONFIG_FILE
    write_config(path, {**read_config(path), "telemetry": False})
    telemetry.forget(context.home)
    return _state(context)

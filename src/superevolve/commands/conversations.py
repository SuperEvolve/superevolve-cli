"""se conversations: the member's conversations with the hosted main agent in this sandbox, so the
agent can find one by what the member sees in their list.

Each conversation works in `~/conversations/<session>` and keeps its state in
`~/.superevolve/conversations/<session>`, where every turn writes the session's title (`title`,
empty when it has none) as it begins. With storage efs both are on the member's Filespace, so a
sandbox that replaced a deleted one lists the same. Listed: each conversation's working directory
(its links resolved, as the agent's own working directory is named), when its last turn began (the
title's modification time, UTC) and its title, the last turned first; one no turn kept a title for
last."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
from pathlib import Path

from ..context import Context
from ..i18n import _
from ..output import Result


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    # For the hosted agent's own sandbox: without help, argparse leaves it out of se --help.
    parser = subcommands.add_parser("conversations", parents=[common], description=_(
        "Lists the hosted agent's conversations in this sandbox: directory, when the last turn began, title."))
    parser.set_defaults(handler=conversations_command)


def listed(home: Path) -> list[dict[str, str | None]]:
    work = home / "conversations"
    if not work.is_dir():
        return []
    root = work.resolve()
    rows: list[tuple[float, dict[str, str | None]]] = []
    for entry in sorted(root.iterdir()):
        if not entry.is_dir():
            continue
        title_file = home / ".superevolve" / "conversations" / entry.name / "title"
        try:
            title = title_file.read_text(encoding="utf-8").strip() or None
            kept = title_file.stat().st_mtime
        except FileNotFoundError:
            title, kept = None, None
        rows.append((-1.0 if kept is None else kept, {
            "directory": str(entry),
            "last_turn": None if kept is None else datetime.fromtimestamp(kept, UTC).isoformat().replace("+00:00", "Z"),
            "title": title,
        }))
    rows.sort(key=lambda row: -row[0])
    return [row for _kept, row in rows]


async def conversations_command(context: Context, args: argparse.Namespace) -> Result:
    found = listed(context.home)
    lines = ["directory\tlast turn\ttitle", *(f"{row['directory']}\t{row['last_turn'] or '-'}\t{row['title'] or '-'}" for row in found)]
    return Result(data={"conversations": found}, lines=lines)

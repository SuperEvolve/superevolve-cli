"""Read an already paired comparison. No account, remote page, or evaluation required."""

from __future__ import annotations

import argparse
import json

from .. import side_panel
from ..comparison import (
    artifacts,
    association,
    attach,
    directory,
    pair_answers,
    read,
    relate,
    save,
    snapshot,
    versions,
)
from ..context import Context
from ..errors import invalid_input
from ..i18n import _
from ..output import Result


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    area = subcommands.add_parser("compare", parents=[common], help=_("compare local outputs side by side without uploading them"),
                                  description=_("Open a local three-column table. Each row needs original, before and after strings. Optional: group and context."))
    area.add_argument("file", nargs="?", help=_("Local JSON file, - for stdin, or omit to reopen saved comparisons"))
    area.add_argument("after", nargs="?", help=_("second answer file or directory"))
    area.add_argument("--title", help=_("comparison title for two answer sets"))
    area.add_argument("--labels", nargs=2, metavar=("LEFT", "RIGHT"), help=_("names for the two sets of replies"))
    area.add_argument("--skill", action="append", help=_("link results to a skill, or open its history without a file"))
    area.add_argument("--change", help=_("what changed in this comparison"))
    area.set_defaults(handler=compare)


async def compare(context: Context, args: argparse.Namespace) -> Result:
    root = directory(context.home)
    if not args.after and (args.title or args.labels):
        raise invalid_input(_("--title and --labels require two answer sets"))
    if args.file is None and args.skill:
        if args.change or len(args.skill) != 1:
            raise invalid_input(_("Open one skill without a file or a change"))
        name = association(args.skill, None)["skills"][0]
        result = Result(data={"skill": name, "local": True}, brief=name)
        side_panel.open_comparison(context, result, "", skill=name)
        return result
    if args.file is None and args.change:
        raise invalid_input(_("A change needs a comparison and a skill"))
    try:
        if args.file is None:
            history = versions(root)
            page = read(root, history[0]["id"]) if history else None
            if not page:
                raise invalid_input(_("No saved comparisons. Open a JSON file with se compare FILE first."))
            count = len(json.loads(page)["rows"])
        else:
            if args.after:
                value = pair_answers(context.path(args.file), context.path(args.after), args.title, args.labels)
            else:
                value = json.loads(context.stdin.read() if args.file == "-" else context.path(args.file).read_text(encoding="utf-8-sig"))
            page, count = snapshot(value)
            detail = artifacts(value)
            skills = args.skill or value.get("skills")
            change = args.change or value.get("change")
            info = association(skills, change) if skills is not None or change is not None else None
            save(root, page)
            if detail:
                attach(root, page, detail)
            if info:
                relate(root, page, info)
    except (OSError, ValueError) as error:
        raise invalid_input(_("Cannot open or save local comparison: {error}").format(error=error)) from error
    result = Result(data={"rows": count, "local": True}, brief=str(count))
    side_panel.open_comparison(context, result, page)
    return result

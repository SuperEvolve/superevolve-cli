"""se trajectory import: an agent's trajectory a member brought in, redacted again and stored as ATIF
(or as redacted text) under ~/files/trajectories, where the hosted main agent reads it."""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime

from superevolve_redaction import (
    RedactionError,
    default_choices,
    load_rules,
    parse_choices,
    words_from_text,
)

from ..context import Context
from ..errors import invalid_input
from ..i18n import _
from ..output import Result
from ..trajectories import (
    Request,
    from_redaction,
    import_trajectory,
    lines_of,
    safe_name,
)


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    trajectories = subcommands.add_parser("trajectory", parents=[common], help=_("import agent trajectories")).add_subparsers(dest="action", metavar=_("<action>"), required=True)
    parser = trajectories.add_parser("import", parents=[common], help=_("redact a trajectory and store it in ~/files/trajectories: a known format becomes ATIF, anything else is kept as redacted text"))
    parser.add_argument("path", help=_("the trajectory file: a Claude Code, Codex (may be .zst) or dsh session, ATIF, or any other UTF-8 text"))
    parser.add_argument("--name", help=_("the file name to use in the directory name; defaults to the name of path (an upload passes the original file name)"))
    parser.add_argument("--choices", metavar="FILE", help=_('the member\'s choices in the preview, as JSON: {"categories": {"<category>": true|false}, "keep": ["<value to keep>"]}'))
    parser.add_argument("--words", metavar="FILE", help=_("more words to remove, one a line, or a .env file (only its values are taken); - reads stdin"))
    parser.add_argument("-o", "--output", metavar="DIR", help=_("the directory to store into; default ~/files/trajectories"))
    parser.set_defaults(handler=import_command)


def _read(context: Context, value: str, what: str) -> str:
    if value == "-":
        return context.stdin.read()
    try:
        return context.path(value).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise invalid_input(_("{path} cannot be read: {error}").format(path=f"{what} {value}", error=error)) from error


async def import_command(context: Context, args: argparse.Namespace) -> Result:
    rules = load_rules()
    path = context.path(args.path)
    if args.choices == "-" and args.words == "-":
        raise invalid_input(_("only one of --choices and --words can read stdin"))
    if not path.is_file():
        raise invalid_input(_("{path} is not a file").format(path=path))
    try:
        with path.open("rb"):
            pass
    except OSError as error:
        raise invalid_input(_("{path} cannot be read: {error}").format(path=path, error=error)) from error
    name = args.name or path.name
    safe_name(name)
    try:
        choices = default_choices() if args.choices is None else parse_choices(json.loads(_read(context, args.choices, "--choices")), rules)
        words = words_from_text("" if args.words is None else _read(context, args.words, "--words"), rules.words)
    except json.JSONDecodeError as error:
        raise from_redaction(RedactionError("redaction_choices_invalid", _("--choices is not JSON: {error}").format(error=error))) from error
    except RedactionError as error:
        raise from_redaction(error) from error
    request = Request(
        path=path, name=name, choices=choices, words=words.words, short_env_values=words.short_env_values,
        into=context.path(args.output) if args.output else context.home / "files" / "trajectories", environ=dict(context.environ),
    )
    record = import_trajectory(request, rules, datetime.now(UTC))
    return Result(data=record, lines=list(lines_of(record)), brief=record["path"])

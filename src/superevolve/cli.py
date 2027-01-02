"""The command line: global flags, one subcommand per area, errors as data, stable exit codes."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import difflib
import os
import re
import subprocess
import sys
import traceback
import webbrowser
from collections.abc import Awaitable, Callable, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, NoReturn, TextIO

from superevolve_sdk import (
    ApiConnectionError,
    ApiError,
    IntegrityError,
    Patience,
    Retry,
)

from . import __version__, autoupdate, panel, telemetry
from .commands import (
    agent,
    agent_connect,
    auth,
    benchmark,
    bridge,
    catalog,
    completion,
    conversations,
    doctor,
    evolve,
    plaza,
    runs,
    skills,
    table,
    tools,
    trajectories,
    update,
    workspace,
)
from .commands import telemetry as telemetry_command
from .comparison import directory
from .comparison_sync import remote
from .comparison_work import Use
from .context import Context, run_program
from .errors import (
    BUG,
    INTERRUPTED,
    USAGE,
    CliError,
    from_failure,
    from_integrity,
    usage,
)
from .i18n import _, activate, system_language
from .output import Output
from .versions import check

if TYPE_CHECKING:
    import httpx

# In the order `se --help` lists them.
AREAS = (auth, workspace, benchmark, runs, table, agent, plaza, evolve, bridge, skills, tools, trajectories, catalog, doctor, update, telemetry_command, completion, conversations)


# argparse's own messages, which it writes in English whatever the language: each is said again
# through the catalog (the pattern is argparse's own wording, stable since Python 3.9).
# What earlier versions called a command, by the parser it was asked of, and what does its work now.
MOVED = {
    ("se", "dataset"): "se benchmark", ("se", "bench"): "se benchmark", ("se", "init"): "se benchmark init", ("se", "check"): "se benchmark check",
    ("se", "run"): "se eval run", ("se", "status"): "se eval status", ("se", "trials"): "se eval trials", ("se", "cancel"): "se eval cancel",
    ("se", "artifacts"): "se eval artifacts", ("se", "download"): "se eval download", ("se", "tasks"): "se eval list", ("se", "compare"): "se table show",
    ("se", "harness"): "se agent", ("se", "agents"): "se plaza", ("se", "skills"): "se agent setup", ("se", "tools"): "se tool", ("se", "trajectories"): "se trajectory",
    ("se skill", "install"): "se agent setup", ("se skill", "update"): "se update",
    ("se benchmark", "start"): "se benchmark author start",
    ("se benchmark author", "answer"): "se benchmark author send", ("se benchmark author", "feedback"): "se benchmark author send",
    ("se benchmark author", "push"): "se benchmark push", ("se benchmark author", "publish"): "se benchmark push",
    ("se evolve", "guidance"): "se evolve comments",
}
_ARGPARSE_MESSAGES = [
    (re.compile(r"the following arguments are required: (?P<names>.+)"), lambda m: _("missing {names}").format(names=m["names"])),
    (re.compile(r"unrecognized arguments: (?P<words>.+)"), lambda m: _("unknown arguments: {words}").format(words=m["words"])),
    (re.compile(r"argument (?P<name>.+?): expected one argument"), lambda m: _("{name} needs a value").format(name=m["name"])),
    (re.compile(r"argument (?P<name>.+?): expected at least one argument"), lambda m: _("{name} needs at least one value").format(name=m["name"])),
    (re.compile(r"argument (?P<name>.+?): invalid (?P<kind>\S+) value: (?P<value>.+)"),
     lambda m: _("{name}: {value} is not a valid {kind}").format(name=m["name"], value=m["value"], kind=m["kind"])),
    (re.compile(r"argument (?P<name>.+?): not allowed with argument (?P<other>.+)"),
     lambda m: _("{name} cannot be used with {other}").format(name=m["name"], other=m["other"])),
    (re.compile(r"one of the arguments (?P<names>.+) is required"), lambda m: _("one of {names} is required").format(names=m["names"])),
    (re.compile(r"ambiguous option: (?P<word>\S+) could match (?P<names>.+)"),
     lambda m: _("{word} could mean {names}; write it out in full").format(word=m["word"], names=m["names"])),
]


class HelpFormatter(argparse.HelpFormatter):
    def add_usage(self, usage: str | None, actions, groups, prefix: str | None = None) -> None:  # type: ignore[no-untyped-def]
        super().add_usage(usage, actions, groups, _("Usage: ") if prefix is None else prefix)


class Parser(argparse.ArgumentParser):
    """A parser that speaks the person's language, suggests the command they meant, and whose
    mistakes are errors with the code `usage` (printed as JSON with --json)."""

    def __init__(self, *args, add_help: bool = True, **kwargs) -> None:  # type: ignore[no-untyped-def]
        super().__init__(*args, add_help=False, formatter_class=HelpFormatter, **kwargs)
        # argparse names these two groups in English and offers no other way to rename them.
        self._positionals.title = _("Arguments")
        self._optionals.title = _("Options")
        if add_help:
            self.add_argument("-h", "--help", action="help", default=argparse.SUPPRESS, help=_("show this help"))

    def add_subparsers(self, **kwargs):  # type: ignore[no-untyped-def]
        kwargs.setdefault("title", _("Commands"))
        return super().add_subparsers(**kwargs)

    def error(self, message: str) -> NoReturn:
        for pattern, say in _ARGPARSE_MESSAGES:
            match = pattern.fullmatch(message)
            if match:
                message = say(match)
                break
        raise CliError("usage", message, USAGE, extra={"hint": _("See {prog} --help").format(prog=self.prog)})

    def _check_value(self, action: argparse.Action, value: object) -> None:
        """A word that is not one of the choices: say so, and name the closest choice."""
        if action.choices is None or value in action.choices:
            return
        choices = [str(choice) for choice in action.choices]
        close = [now] if (now := MOVED.get((self.prog, str(value)))) else difflib.get_close_matches(str(value), choices, n=1)
        if isinstance(action, argparse._SubParsersAction):
            message = _('unknown command "{word}" for "{prog}"').format(word=value, prog=self.prog)
            hint = (_("Did you mean {command}?").format(command=now or f"{self.prog} {close[0]}") if close
                    else _("See {prog} --help for every command").format(prog=self.prog))
        else:
            name = "/".join(action.option_strings) or action.metavar or action.dest
            message = _("{name} cannot be {word}; it is one of {choices}").format(name=name, word=value, choices=", ".join(choices))
            hint = _("Did you mean {choice}?").format(choice=close[0]) if close else None
        raise CliError("usage", message, USAGE, extra={"hint": hint} if hint else None)


def common_flags() -> argparse.ArgumentParser:
    """--json, --quiet and --api, taken after any subcommand as well as before it. A plain parser:
    its groups keep argparse's titles, so each subcommand's Parser takes its flags into its own
    groups (one "Options" section) before giving those groups their translated titles."""
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help=_("print one JSON document; on an error, print {\"error\": {...}} on stderr"))
    common.add_argument("-q", "--quiet", action="store_true", default=argparse.SUPPRESS, help=_("print no progress; print the result as a single value (an id)"))
    common.add_argument("--workspace", metavar="ID", default=argparse.SUPPRESS, help=_("the workspace for this request; defaults to SE_WORKSPACE_ID or the account's default workspace"))
    common.add_argument("--api", metavar="URL", default=argparse.SUPPRESS, help=_("the address to use this time; overrides SE_API and the config file"))
    return common


def build_parser() -> Parser:
    parser = Parser(prog="se", description=_("The SuperEvolve command line: author benchmarks in the cloud, upload them, run evaluations, evolve agents, accept new versions, install the SuperEvolve skills, and import agent trajectories."))
    parser.add_argument("--version", action="version", version=f"se {__version__}", help=_("show the version"))
    parser.add_argument("--json", action="store_true", default=False, help=argparse.SUPPRESS)
    parser.add_argument("-q", "--quiet", action="store_true", default=False, help=argparse.SUPPRESS)
    parser.add_argument("--workspace", metavar="ID", default=None, help=_("the workspace for this request"))
    parser.add_argument("--api", metavar="URL", default=None, help=argparse.SUPPRESS)
    subcommands = parser.add_subparsers(dest="command", metavar=_("<command>"), parser_class=Parser)
    common = common_flags()
    for area in AREAS:
        area.register(subcommands, common)
    agent_connect.register_site(subcommands, common)
    return parser


def _report(out: Output, error: CliError, recorder: telemetry.Recorder) -> int:
    recorder.error_code = error.code
    out.error(error)
    return error.exit_code


_CHECK_SUBCOMMANDS = frozenset({"static", "sandbox", "agent", "-h", "--help"})


def _normalize_check_args(words: list[str]) -> list[str]:
    """Allow `se benchmark check <dir>` as shorthand for `se benchmark check sandbox <dir>`."""
    out = list(words)
    i = 0
    while i < len(out):
        tok = out[i]
        if tok in ("--workspace", "--api"):
            i += 2
            continue
        if tok.startswith("-"):
            i += 1
            continue
        if tok == "benchmark" and i + 1 < len(out) and out[i + 1] == "check":
            j = i + 2
            # Skip any options immediately after `check` that take values or flags
            while j < len(out) and out[j].startswith("-") and out[j] not in ("-h", "--help"):
                if out[j] in ("--workspace", "--api", "--request-id", "--check-id", "--target-driver", "--target-model", "--target-agent", "--max-target-score"):
                    j += 2
                else:
                    j += 1
            if j < len(out) and out[j] not in _CHECK_SUBCOMMANDS:
                out.insert(i + 2, "sandbox")
        break
    return out


def main(
    argv: Sequence[str] | None = None, *, environ: Mapping[str, str] | None = None, home: Path | None = None, cwd: Path | None = None,
    stdin: TextIO | None = None, stdout: TextIO | None = None, stderr: TextIO | None = None,
    transport: httpx.AsyncBaseTransport | None = None, poll: float = 5.0, retry: Retry = Retry(), patience: Patience = Patience(),
    browser: Callable[[str], bool] = webbrowser.open, sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    runner: Callable[[list[str]], subprocess.CompletedProcess[str]] = run_program, auto_update: bool = False,
) -> int:
    """Runs one command and returns its exit code (errors.py lists them). The keyword arguments
    stand in for the process's own (tests give a fake API as `transport`, and shorter waits)."""
    words = _normalize_check_args(list(sys.argv[1:] if argv is None else argv))
    environment = os.environ if environ is None else environ
    out = Output(stdout or sys.stdout, stderr or sys.stderr, json_mode="--json" in words, quiet="--quiet" in words or "-q" in words)
    recorder, code = telemetry.Recorder(), BUG
    try:
        code = _run(words, recorder, out, environ=environment, home=home or Path.home(), cwd=cwd or Path.cwd(), stdin=stdin or sys.stdin, transport=transport,
                    poll=poll, retry=retry, patience=patience, browser=browser, sleep=sleep, runner=runner)
        return code
    finally:
        if recorder.command not in telemetry.PRIVATE:
            telemetry.report(recorder, code, words, home=home or Path.home(), environ=environment, out=out)
            if auto_update and words[:1] != ["update"]:
                autoupdate.start(home or Path.home(), environment)


def _run(words: list[str], recorder: telemetry.Recorder, out: Output, *, environ: Mapping[str, str], home: Path, cwd: Path, stdin: TextIO, **given: Any) -> int:
    environment = environ
    # What the version check needs, once there is a command to speak of and a context to call with,
    # and whether the person stopped this command: someone who pressed Ctrl-C wants se to stop now,
    # not to make one more call.
    context, command, stopped, use = None, None, False, None
    try:
        activate(system_language(environment))
        parser = build_parser()
        completion.complete(parser)
        recorder.command = telemetry.command_name(parser, words)
        with contextlib.redirect_stdout(out.stdout):  # --help and --version print where results go
            args = parser.parse_args(words)
        if (named := f"{args.command} {getattr(args, 'action', '')}") in telemetry.PRIVATE:
            recorder.command = named  # argparse also accepts abbreviated global flags
        if args.command is None:
            if out.json_mode:
                raise usage(_("no command given (see se --help)"))
            out.stdout.write(parser.format_help())
            return 0
        out.json_mode, out.quiet, command = args.json, args.quiet, args.command
        if args.workspace is not None:
            if not args.workspace.strip():
                raise usage(_("the workspace id is empty"))
            environment = {**environment, "SE_WORKSPACE_ID": args.workspace}
        context = Context(
            out=out, environ=environment, home=home, cwd=cwd, stdin=stdin, api_flag=args.api, observe=recorder.observe, **given,
        )
        if command in WORKS:
            use = Use(directory(home))
        result = asyncio.run(args.handler(context, args))
        from .side_panel import link_result
        link_result(context, result)
    except CliError as error:
        return _report(out, error, recorder)
    except (ApiError, ApiConnectionError) as error:
        return _report(out, from_failure(error), recorder)
    except IntegrityError as error:
        return _report(out, from_integrity(error), recorder)
    except KeyboardInterrupt:
        stopped = True
        return _report(out, CliError("interrupted", _("interrupted: only the wait on this computer stopped; work already started in the cloud goes on"), INTERRUPTED), recorder)
    except SystemExit as exit_:
        recorder.help = True
        return exit_.code if isinstance(exit_.code, int) else 0
    except Exception as error:  # A fault in se itself: reported with a code, and its traceback for a person.
        if not out.json_mode:
            traceback.print_exc(file=out.stderr)
        return _report(out, CliError("cli_bug", f"{type(error).__name__}: {error}", BUG), recorder)
    else:
        out.result(result)
        return result.exit_code
    finally:
        recorder.finish()
        if context is not None and command in WORKS:
            _leave(context, use, asks=not stopped)
        # Last of all, after the result and after any error: once a day, whether the platform runs a
        # newer se than this one.
        if context is not None and not stopped and recorder.command not in telemetry.PRIVATE:
            check(context, command)


WORKS = ("table", "benchmark", "eval", "evolve")  # The commands that work on tables.


def _leave(context: Context, use: Use | None, *, asks: bool) -> None:
    """What is left of the tables goes to the workspace, and from this computer."""
    if use is None:
        return
    place: dict[str, str] = {}

    def whose() -> dict[str, str]:
        with contextlib.suppress(CliError):
            place.update(remote(context.settings, context.environ) if asks else {})
        return place
    with contextlib.suppress(OSError):
        # In a conversation in the cloud every process ends with the command.
        stay = use.leave(whose, later=None if context.environ.get("SE_SESSION_ID") else lambda to: panel.send({"send": str(use.root), **to}, context.environ))
        if stay and asks:
            told = _("Not in your workspace yet, so kept on this computer until the next se table command: {tables}") if place else _("You are not signed in, so these tables are kept on this computer. Run se login, and the next se table command moves them to your workspace: {tables}")
            context.out.notice("table_kept_here", told.format(tables=", ".join(stay)))


def run() -> NoReturn:
    sys.exit(main(auto_update=True))

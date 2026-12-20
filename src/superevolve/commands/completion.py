"""se completion: the shell code that completes se's commands and options as you type.

argcomplete does the completing: the code `se completion` prints runs `se` itself with the words typed
so far (in `_ARGCOMPLETE` and the variables beside it), and `complete` answers from the same parser that
reads the command line, so the completions never drift from the commands."""

from __future__ import annotations

import argparse

import argcomplete

from ..context import Context
from ..i18n import _
from ..output import Result

SHELLS = ("bash", "zsh", "fish")
# Commands registered without help, so --help leaves them out: completion leaves them out too.
HIDDEN = ("conversations",)


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    parser = subcommands.add_parser("completion", parents=[common], help=_("print the shell code that completes se's commands and options"), description=_(
        "Prints the code your shell runs to complete se's commands, options and choices as you type. "
        "bash: add eval \"$(se completion bash)\" to ~/.bashrc. zsh: add eval \"$(se completion zsh)\" to ~/.zshrc. "
        "fish: se completion fish > ~/.config/fish/completions/se.fish"))
    parser.add_argument("shell", choices=SHELLS, help=_("the shell: {shells}").format(shells=", ".join(SHELLS)))
    parser.set_defaults(handler=completion_command)


def complete(parser: argparse.ArgumentParser) -> None:
    """When the shell asks for completions (the code `se completion` prints sets _ARGCOMPLETE), answers
    them and ends the process; otherwise returns at once."""
    argcomplete.autocomplete(parser, exclude=HIDDEN)


async def completion_command(context: Context, args: argparse.Namespace) -> Result:
    code = argcomplete.shellcode(["se"], shell=args.shell)
    return Result(data={"shell": args.shell, "code": code}, raw=code.encode())

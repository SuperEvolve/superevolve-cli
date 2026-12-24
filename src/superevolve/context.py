"""What a command runs with: the settings (read once, when first needed), the output, the client."""

from __future__ import annotations

import contextlib
import functools
import shutil
import subprocess
import tempfile
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, TextIO

from superevolve_sdk import Client, Patience, Retry, pack_directory
from superevolve_sdk.client import Observer

from . import CLIENT
from .config import Settings, resolve
from .errors import AUTH, CliError, invalid_input
from .i18n import _
from .output import Output

if TYPE_CHECKING:
    import httpx


@dataclass
class Context:
    out: Output
    environ: Mapping[str, str]
    home: Path
    cwd: Path
    stdin: TextIO
    api_flag: str | None
    transport: httpx.AsyncBaseTransport | None
    poll: float
    retry: Retry
    patience: Patience
    # How se opens a page in a browser, waits out a delay a service asks for (the device sign-in),
    # and runs another program to the end (se update's installer): webbrowser.open, asyncio.sleep
    # and run_program, or what a test gives instead.
    browser: Callable[[str], bool]
    sleep: Callable[[float], Awaitable[None]]
    runner: Callable[[list[str]], subprocess.CompletedProcess[str]]
    # Told of every request a command makes (telemetry.py).
    observe: Observer | None = None

    @functools.cached_property
    def settings(self) -> Settings:
        settings = resolve(self.home, self.environ, self.api_flag)
        if settings.key is not None:
            self.out.secrets.append(settings.key)
        return settings

    def client(self, settings: Settings | None = None, *, workspace_id: str | None = None, signed: bool = True) -> Client:
        """A client of the services the settings name; a command that calls one needs an address
        and a key (all but signing in, `signed=False`, which sends none), and says how to give them
        when either is missing. It acts in the workspace --workspace or SE_WORKSPACE_ID names, else
        in `workspace_id` (where a pulled copy came from), else in the account's default one."""
        chosen = settings or self.settings
        if chosen.api is None:
            raise CliError("not_configured", _("no address to call: run se login first, or set SE_API"), AUTH)
        if signed and chosen.key is None:
            raise CliError("not_configured", _("no API key: run se login first, or set SE_KEY"), AUTH)
        # In a member sandbox each turn of the agent has its session's id: what `se` starts there
        # reports its result back to that conversation.
        session_id = self.environ.get("SE_SESSION_ID") or None
        workspace = self.environ.get("SE_WORKSPACE_ID") or workspace_id
        return Client(
            base_url=chosen.api, services=chosen.services, api_key=chosen.key if signed else None, session_id=session_id, workspace_id=workspace, client=CLIENT, retry=self.retry,
            transport=self.transport, observe=self.observe,
        )

    def path(self, value: str) -> Path:
        """A path the command line names, relative to the working directory."""
        return (self.cwd / Path(value).expanduser()).resolve()


def run_program(command: list[str]) -> subprocess.CompletedProcess[str]:
    """Runs a program to the end and gives back what it printed: how se runs an installer."""
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)


def pack(directory: Path) -> Path:
    """The directory as a tar.gz in a temporary directory of its own (the caller removes that
    directory); a link or a device file in it is refused, as a package holds only files and directories."""
    try:
        return pack_directory(directory)
    except ValueError as error:
        raise invalid_input(str(error)) from error


@contextlib.contextmanager
def packed(directory: Path) -> Iterator[Path]:
    """The directory as a tar.gz (pack) while the block runs; removed with its temporary directory after."""
    archive = pack(directory)
    try:
        yield archive
    finally:
        shutil.rmtree(archive.parent)


def write_whole(path: Path, text: str) -> None:
    """Writes the file whole or not at all: the text goes to a file beside it, which then takes its place."""
    with tempfile.TemporaryDirectory(dir=path.parent) as work:
        staged = Path(work) / path.name
        staged.write_text(text, encoding="utf-8")
        staged.replace(path)


async def chunks(path: Path) -> AsyncIterator[bytes]:
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            yield chunk

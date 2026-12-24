"""What `se` prints: a result on stdout (one JSON document with --json, short lines without),
progress on stderr (never with --json or --quiet), a notice on stderr (always: something the reader
must know before the result, one JSON line with --json), an error on stderr. Keys never appear: the
configured key and any `Bearer` token are replaced by `***` in everything printed as text.

Colour and tables drawn to the terminal's width are only for a person at a terminal (the stream is
a TTY). Anything else, a pipe or a file or another program, gets the same words as plain lines in a
layout that does not change with the terminal."""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, TextIO

from rich.console import Console
from rich.table import Table as RichTable
from rich.text import Text

from .errors import CliError
from .i18n import _

# A bearer token is a run of token characters; "Bearer <API key>" in a service's message is not one.
_BEARER = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]{8,}")


@dataclass(frozen=True)
class Table:
    """Rows for a person under a header. Columns listed in `right` hold numbers and are aligned
    right; `notes` follow the rows (what a mark in a cell means)."""

    headers: list[str]
    rows: list[list[str]]
    right: frozenset[int] = frozenset()
    notes: list[str] = field(default_factory=list)


@dataclass
class Result:
    """A command's result: `data` for --json, `lines` (then `table`) for a person, `brief` (one
    value, an id) for --quiet, `raw` bytes written as they are instead of lines (a file's content),
    the exit code."""

    data: dict[str, Any]
    lines: list[str] = field(default_factory=list)
    brief: str | None = None
    raw: bytes | None = None
    exit_code: int = 0
    table: Table | None = None


def width(text: str) -> int:
    """Columns a terminal gives `text`: a wide character (Chinese) takes two."""
    return sum(2 if unicodedata.east_asian_width(char) in "WF" else 1 for char in text)


def plain_table(table: Table) -> list[str]:
    """The table as lines: columns two spaces apart, padded by width, no trailing spaces."""
    rows = [table.headers, *table.rows]
    widths = [max(width(row[column]) for row in rows) for column in range(len(table.headers))]
    lines = []
    for row in rows:
        cells = [
            " " * (widths[column] - width(cell)) + cell if column in table.right else cell + " " * (widths[column] - width(cell))
            for column, cell in enumerate(row)
        ]
        lines.append("  ".join(cells).rstrip())
    return [*lines, *table.notes]


class Output:
    def __init__(self, stdout: TextIO, stderr: TextIO, *, json_mode: bool, quiet: bool) -> None:
        self.stdout = stdout
        self.stderr = stderr
        self.json_mode = json_mode
        self.quiet = quiet
        self.secrets: list[str] = []

    def redact(self, text: str) -> str:
        for secret in self.secrets:
            text = text.replace(secret, "***")
        return _BEARER.sub(r"\1***", text)

    def terminal(self, stream: TextIO) -> Console | None:
        """A console that draws to `stream` when a person is reading it; None otherwise."""
        if not stream.isatty():
            return None
        return Console(file=stream, highlight=False, markup=False, emoji=False)

    def progress(self, line: str) -> None:
        if self.json_mode or self.quiet:
            return
        console = self.terminal(self.stderr)
        if console is None:
            self.stderr.write(self.redact(line) + "\n")
        else:
            console.print(Text(self.redact(line), style="dim"))
        self.stderr.flush()

    @contextmanager
    def download(self, label: str) -> Iterator[Callable[[int, int | None], None] | None]:
        """What to call with the bytes that came and how many there are: at a terminal it draws a
        bar, gone when the download is; anywhere else the label is one progress line."""
        console = None if self.json_mode or self.quiet else self.terminal(self.stderr)
        if console is None:
            self.progress(label)
            yield None
            return
        # Here, not above: every other command would load it for nothing.
        from rich.progress import (
            BarColumn,
            DownloadColumn,
            Progress,
            TextColumn,
            TransferSpeedColumn,
        )

        columns = (TextColumn("{task.description}"), BarColumn(bar_width=28), DownloadColumn(), TransferSpeedColumn())
        with Progress(*columns, console=console, transient=True) as shown:
            task = shown.add_task(self.redact(label), total=None)
            yield lambda got, total: shown.update(task, completed=got, total=total)

    def notice(self, code: str, message: str, **extra: Any) -> None:
        """What the reader has to know even when no progress is shown (a choice made for them, how to
        make another, a link to open): with --json a {"notice": {"code", "message", ...extra}} line,
        else "Notice: <message>"."""
        if self.json_mode:
            self.stderr.write(self.redact(json.dumps({"notice": {"code": code, "message": message, **extra}}, ensure_ascii=False)) + "\n")
        else:
            console = self.terminal(self.stderr)
            if console is None:
                self.stderr.write(self.redact(_("Notice: {message}").format(message=message)) + "\n")
            else:
                console.print(Text.assemble((_("Notice: "), "bold yellow"), self.redact(message)))
        self.stderr.flush()

    def result(self, result: Result) -> None:
        if self.json_mode:
            self.stdout.write(self.redact(json.dumps(result.data, ensure_ascii=False)) + "\n")
        elif result.raw is not None:
            self.stdout.flush()
            self.stdout.buffer.write(result.raw)
            self.stdout.buffer.flush()
            return
        elif self.quiet and result.brief is not None:
            self.stdout.write(self.redact(result.brief) + "\n")
        else:
            console = self.terminal(self.stdout)
            for line in result.lines:
                mark = {"✓": "green", "✗": "red"}.get(line[:1])
                if console is not None and mark:
                    console.print(Text.assemble((line[:1], mark), self.redact(line[1:])), soft_wrap=True)
                else:
                    self.stdout.write(self.redact(line) + "\n")
            if result.table is not None:
                self.table(result.table)
        self.stdout.flush()

    def table(self, table: Table) -> None:
        console = self.terminal(self.stdout)
        if console is None:
            for line in plain_table(table):
                self.stdout.write(self.redact(line) + "\n")
            return
        # Number columns are padded here: rich drops the trailing space that keeps "12 " under "2*".
        rows = [table.headers, *table.rows]
        widths = [max(width(row[column]) for row in rows) for column in range(len(table.headers))]
        padded = [[" " * (widths[column] - width(cell)) + cell if column in table.right else cell for column, cell in enumerate(row)] for row in rows]
        drawn = RichTable(box=None, pad_edge=False, show_edge=False, header_style="bold", padding=(0, 2, 0, 0))
        for column, header in enumerate(padded[0]):
            drawn.add_column(self.redact(header), no_wrap=column != len(table.headers) - 1, overflow="fold")
        for row in padded[1:]:
            drawn.add_row(*(self.redact(cell) for cell in row))
        console.print(drawn)
        for note in table.notes:
            console.print(Text(self.redact(note), style="dim"))

    def error(self, error: CliError) -> None:
        if self.json_mode:
            body = {"code": error.code, "message": error.message, "request_id": error.request_id, **error.extra}
            self.stderr.write(self.redact(json.dumps({"error": body}, ensure_ascii=False)) + "\n")
            self.stderr.flush()
            return
        tasks = [f"  {task.get('task_id')}: {task.get('error')}" for task in error.extra.get("invalid_tasks", [])]
        hint = [f"  {error.extra['hint']}"] if error.extra.get("hint") else []
        console = self.terminal(self.stderr)
        if console is None:
            request = [_("  request id {request_id}").format(request_id=error.request_id)] if error.request_id else []
            for line in [_("Error: {message} ({code})").format(message=error.message, code=error.code), *tasks, *hint, *request]:
                self.stderr.write(self.redact(line) + "\n")
        else:
            console.print(Text.assemble((_("Error: "), "bold red"), self.redact(error.message)))
            for line in [*tasks, *hint]:
                console.print(Text(self.redact(line)))
            if error.request_id:
                where = _("{code} · request id {request_id}").format(code=error.code, request_id=error.request_id)
                console.print(Text(f"  {self.redact(where)}", style="dim"))
        self.stderr.flush()

"""Server-sent events: a stream read as the HTML standard reads it, and followed across cuts."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass

import httpx

from .client import Retry
from .errors import ApiConnectionError


@dataclass(frozen=True)
class ServerEvent:
    """One message: its own id (None when it has no `id:` line), its event type, its data."""

    id: str | None
    event: str
    data: str


async def server_events(lines: AsyncIterator[str], on_comment: Callable[[], None] | None = None) -> AsyncIterator[ServerEvent]:
    """The messages of a text/event-stream body given line by line: `data` lines joined by a
    newline, `event` the type (`message` without one), a line starting with `:` a comment (`: ping`,
    the server's heartbeat), passed to `on_comment` and nothing else."""
    data: list[str] = []
    event = ""
    id_: str | None = None
    async for line in lines:
        if line == "":
            if data:
                yield ServerEvent(id_, event or "message", "\n".join(data))
            data, event, id_ = [], "", None
            continue
        if line.startswith(":"):
            if on_comment is not None:
                on_comment()
            continue
        field, _, value = line.partition(":")
        value = value[1:] if value.startswith(" ") else value
        if field == "data":
            data.append(value)
        elif field == "event":
            event = value
        elif field == "id" and "\0" not in value:
            id_ = value


def _after(id_: str | None, last: str | None) -> bool:
    if id_ is None or last is None or not id_.isdigit() or not last.isdigit():
        return True
    return int(id_) > int(last)


async def follow(
    open_stream: Callable[[str | None], Awaitable[httpx.Response]],
    *,
    last_event_id: str | None,
    is_last: Callable[[ServerEvent], bool],
    end_is_last: bool,
    reopen: Retry,
) -> AsyncIterator[ServerEvent]:
    """A stream followed across cuts: when the connection is cut, or the server ends the stream
    before `is_last` says it is over (unless `end_is_last`), it is opened again from the last event
    id received (`open_stream(last)` sends it as `Last-Event-ID`), and a message at or before that
    id, replayed, is not given twice. A stream opened `reopen.attempts` times in a row that brought
    nothing new (no message, no heartbeat) is given up as an ApiConnectionError. Failing to open it
    is raised as the client raised it (after its own tries)."""
    last = last_event_id
    idle = 0
    while True:
        response = await open_stream(last)
        alive = False
        cut: Exception | None = None

        def heartbeat() -> None:
            nonlocal alive
            alive = True

        try:
            async for message in server_events(response.aiter_lines(), heartbeat):
                if not _after(message.id, last):
                    continue
                alive = True
                last = message.id or last
                yield message
                if is_last(message):
                    return
            if end_is_last:
                return
        except httpx.TransportError as error:
            cut = error
        finally:
            await response.aclose()
        idle = 0 if alive else idle + 1
        if idle >= reopen.attempts:
            raise ApiConnectionError(f"the stream was cut {idle} times in a row before anything came") from cut
        await asyncio.sleep(reopen.delay)

"""The streams of the contract: an account's authoring events, and a hosted session's background results."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from . import models
from .client import Client, Retry, parsed
from .errors import ApiError, invalid_response
from .sse import ServerEvent, follow

T = TypeVar("T")
REOPEN = Retry(attempts=3, delay=1.0)
_STREAM = {"accept": "text/event-stream"}


@dataclass(frozen=True)
class Streamed(Generic[T]):
    """One event of a stream, with its id: the cursor to resume after it."""

    id: str
    event: T


def _data(message: ServerEvent) -> dict[str, Any]:
    try:
        return json.loads(message.data)
    except ValueError as error:
        raise invalid_response(f"a {message.event} event whose data is not JSON", None, message.data) from error


def _streamed(message: ServerEvent, event: T) -> Streamed[T]:
    if message.id is None:
        raise invalid_response(f"a {message.event} event without an id", None, message.data)
    return Streamed(message.id, event)


def _last_event_id(last: str | None) -> dict[str, str]:
    return {} if last is None else {"last-event-id": last}


async def follow_authoring_events(client: Client, *, job_id: str, after: str | None = None, reopen: Retry = REOPEN) -> AsyncIterator[Streamed[dict[str, Any]]]:
    """Follow one AutoBench job. Its event sequence is also the reconnect cursor."""
    async def open_stream(last: str | None):
        query = {"after_seq": after if last is None else last}
        return await client.send("GET", "/v1/jobs/{job_id}/events", engine="autobench", path={"job_id": job_id},
                                 query=query, headers=_STREAM, stream=True)

    async for message in follow(open_stream, last_event_id=None, is_last=lambda _: False, end_is_last=False, reopen=reopen):
        if message.event == "problem":
            raise ApiError.of_problem(_data(message))
        yield _streamed(message, _data(message))


async def follow_results(client: Client, session_id: str, *, after: int | None = None, live: bool = False, reopen: Retry = REOPEN) -> AsyncIterator[Streamed[models.TaskResult]]:
    """The results of the background tasks a hosted session started (GET
    /v1/sessions/{session_id}/results): those after `after` first, then, with `live`, each new one
    for as long as the caller reads; without, it ends after the replay. A cut connection is opened
    again from the last result received. The session itself (its turns, what its agent writes) is
    ACP's: speak to it with an ACP client at /v1/acp."""

    async def open_stream(last: str | None):
        return await client.send(
            "GET", "/v1/sessions/{session_id}/results", path={"session_id": session_id},
            query={"after": after if last is None else None, "live": "true" if live else None}, headers={**_STREAM, **_last_event_id(last)}, stream=True,
        )

    async for message in follow(open_stream, last_event_id=None, is_last=lambda _: False, end_is_last=not live, reopen=reopen):
        yield _streamed(message, parsed(models.TaskResult, _data(message), f"a {message.event} event", None))

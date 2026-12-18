"""Waiting: reading something until it is done, through failures that pass while the work goes on."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TypeVar

from .errors import ApiConnectionError, ApiError

T = TypeVar("T")


@dataclass(frozen=True)
class Patience:
    """How long a wait keeps reading through failures that may pass (`passes`). From the first
    failure in a row it reads again after `delay` seconds, the wait doubling up to `max_delay`, until
    `seconds` have passed; then the last failure is raised. A reading that comes back starts over.
    Each read is a GET, which the client itself tries `Retry.attempts` times first."""

    seconds: float = 300.0
    delay: float = 2.0
    max_delay: float = 30.0


def passes(error: ApiError | ApiConnectionError) -> bool:
    """No answer, a code the contract marks retryable, or a 5xx that is not the contract's Error (a
    proxy's or gateway's page). A code the contract marks not retryable (`internal_error`,
    `engine_unconfigured`) does not pass by waiting, nor does a refusal."""
    if isinstance(error, ApiConnectionError):
        return True
    return error.retryable or (error.code is None and error.status is not None and error.status >= 500)


async def read_until(
    read: Callable[[], Awaitable[T]], done: Callable[[T], bool], *, interval: float, patience: Patience, on_reading: Callable[[T], None] | None = None,
) -> T:
    """Reads every `interval` seconds until `done` says a reading is the last, passing each to
    `on_reading`; a failure that passes is read through as `patience` says."""
    failing_since: float | None = None
    pause = patience.delay
    while True:
        try:
            reading = await read()
        except (ApiError, ApiConnectionError) as error:
            if not passes(error):
                raise
            now = time.monotonic()
            failing_since = now if failing_since is None else failing_since
            waited = now - failing_since
            if waited >= patience.seconds:
                error.add_note(f"read again for {waited:.0f} s after the first failure, {patience.seconds:.0f} s at most")
                raise
            await asyncio.sleep(min(pause, patience.seconds - waited))
            pause = min(pause * 2, patience.max_delay)
            continue
        failing_since, pause = None, patience.delay
        if on_reading is not None:
            on_reading(reading)
        if done(reading):
            return reading
        await asyncio.sleep(interval)

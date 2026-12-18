"""Waiting for an eval run."""

from __future__ import annotations

from collections.abc import Callable

from . import models
from .client import Client
from .waiting import Patience, read_until


async def wait_for_eval_run(
    client: Client, run_id: str, *, interval: float = 5.0, patience: Patience = Patience(),
    on_reading: Callable[[models.EvalRun], None] | None = None,
) -> models.EvalRun:
    """Reads an eval run every `interval` seconds until it has `settled`: ended for good, its
    trials' files kept, its sandboxes and model calls charged. Each reading is passed to
    `on_reading`; the last one is returned. A read that fails in a way that may pass (no answer, a
    retryable code, a gateway's 5xx) is tried again as `patience` says while the run goes on in the
    cloud; past it, the last failure is raised."""
    return await read_until(
        lambda: client.get("/v1/eval-runs/{run_id}", path={"run_id": run_id}, model=models.EvalRun),
        lambda run: run.settled, interval=interval, patience=patience, on_reading=on_reading,
    )

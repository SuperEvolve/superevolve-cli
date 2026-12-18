"""New-version acceptances: waiting for the two evaluations on test, and the approved bundle."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from . import models
from ._download import save_verified
from .client import Client
from .errors import IntegrityError
from .waiting import Patience, read_until


async def wait_for_acceptance(
    client: Client, acceptance_id: str, *, interval: float = 10.0, patience: Patience = Patience(),
    on_reading: Callable[[models.Acceptance], None] | None = None,
) -> models.Acceptance:
    """Reads an acceptance every `interval` seconds while it is `evaluating` (each read moves it on
    from molt's two evaluations on the held-out split), passing each reading to `on_reading`.
    Returns the first reading in another state: `pending` with both scores, or `failed`, `rejected`
    (withdrawn meanwhile) or `approved`. A read that fails in a way that may pass is tried again as
    `patience` says; past it, the last failure is raised."""
    return await read_until(
        lambda: client.get("/v1/acceptances/{acceptance_id}", engine="molt", path={"acceptance_id": acceptance_id}, model=models.Acceptance),
        lambda acceptance: acceptance.state != "evaluating", interval=interval, patience=patience, on_reading=on_reading,
    )


async def download_accepted_bundle(client: Client, acceptance_id: str, out_file: Path) -> str:
    """Writes the approved candidate's bundle (GET /v1/acceptances/{acceptance_id}/bundle) to
    `out_file`, streamed through `<out_file>.part`, and returns its SHA-256 once it matches the
    `X-Bundle-SHA256` the service sent. Bytes under another digest, or an answer without one, raise
    IntegrityError; a connection cut while the bytes come raises ApiConnectionError. On any failure
    no file is left."""
    route = "/v1/acceptances/{acceptance_id}/bundle"
    response = await client.send("GET", route, engine="molt", path={"acceptance_id": acceptance_id}, headers={"accept": "application/octet-stream"}, stream=True)
    expected = response.headers.get("x-bundle-sha256")
    if expected is None:
        await response.aclose()
        raise IntegrityError(f"the bundle of {acceptance_id} came without X-Bundle-SHA256", None, None)
    return await save_verified(response, out_file, expected.lower(), f"the bundle of {acceptance_id} (the service sent X-Bundle-SHA256 {expected.lower()})",
                               client.engine_url("molt", route, {"acceptance_id": acceptance_id}))

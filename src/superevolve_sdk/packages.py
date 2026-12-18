"""The platform's packages, released on their own: the version a channel points at, and that
version's bytes, kept only when they have the pointer's digest. Today one package, agent-packages
(the SuperEvolve skills and the hosted main agent's instructions)."""

from __future__ import annotations

from pathlib import Path

from . import models
from ._download import save_verified
from .client import Client
from .errors import IntegrityError


async def agent_packages_pointer(client: Client, channel: str) -> models.PackagePointer:
    """The version of agent-packages `channel` (prod, beta) points at
    (GET /v1/packages/agent-packages/{channel}); `channel_not_found` when nothing is published there."""
    return await client.get("/v1/packages/agent-packages/{channel}", path={"channel": channel}, model=models.PackagePointer)


async def download_agent_packages(client: Client, pointer: models.PackagePointer, out_file: Path) -> None:
    """Writes the version `pointer` names (GET /v1/packages/agent-packages/bundles/{sha256}) to
    `out_file` through `<out_file>.part`, kept only when its bytes have the pointer's SHA-256: the
    digest checked is the pointer's, not one the answer brings. An answer whose X-Bundle-SHA256 names
    another digest, or bytes that do not match, raise IntegrityError and leave no file."""
    route = "/v1/packages/agent-packages/bundles/{sha256}"
    path = {"sha256": pointer.sha256}
    response = await client.send("GET", route, path=path, headers={"accept": "application/gzip"}, stream=True)
    served = (response.headers.get("x-bundle-sha256") or "").lower()
    if served != pointer.sha256:
        await response.aclose()
        raise IntegrityError(f"agent-packages {pointer.sha256} was served as X-Bundle-SHA256 {served or '(none)'}", pointer.sha256, served or None)
    await save_verified(response, out_file, pointer.sha256, f"agent-packages on {pointer.channel} (its pointer names {pointer.sha256})", client.url(route, path))

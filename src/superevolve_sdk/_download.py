"""Streaming a file the service serves under a digest to disk, kept only when its bytes match."""

from __future__ import annotations

import hashlib
from pathlib import Path

import httpx

from .errors import ApiConnectionError, IntegrityError


async def save_verified(response: httpx.Response, out_file: Path, expected: str | None, what: str, url: str) -> str:
    """Writes `response`'s body to `out_file` through `<out_file>.part` and returns its SHA-256 once
    it equals `expected` (None: an answer streamed as the service makes it, which no digest can come
    with). Bytes under another digest raise IntegrityError; a connection cut while the bytes come
    raises ApiConnectionError. On any failure no file is left. Closes the response."""
    partial = out_file.with_name(f"{out_file.name}.part")
    digest = hashlib.sha256()
    try:
        with partial.open("wb") as file:
            try:
                async for chunk in response.aiter_bytes():
                    digest.update(chunk)
                    file.write(chunk)
            except httpx.TransportError as error:
                raise ApiConnectionError(f"GET {url}: cut off while {what} came") from error
        actual = digest.hexdigest()
        if expected is not None and actual != expected:
            raise IntegrityError(f"{what} has SHA-256 {actual}, not {expected}", expected, actual)
        partial.replace(out_file)
    except BaseException as error:
        try:
            partial.unlink(missing_ok=True)
        except OSError as cleanup:
            error.add_note(f"{partial} could not be removed: {cleanup}")
        raise
    finally:
        await response.aclose()
    return actual

"""Uploads: a dataset package in parts, a harness as it is, and the SHA-256 they are known by."""

from __future__ import annotations

import asyncio
import hashlib
import re
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from . import models
from .client import Client
from ._download import save_verified
from .errors import IntegrityError
from .waiting import Patience, read_until

# How much of a package is read at a time to hash it, or to stream a harness.
_SLICE = 8 * 1024 * 1024


@dataclass(frozen=True)
class UploadProgress:
    """Where an upload is: hashing (bytes), sending (parts) or checking."""

    phase: Literal["hashing", "sending", "checking"]
    done: int = 0
    total: int = 0


def sha256_of(package: Path, on_progress: Callable[[int, int], None] | None = None) -> str:
    """The SHA-256 of a file, read a slice at a time: never whole in memory."""
    digest = hashlib.sha256()
    total = package.stat().st_size
    done = 0
    with package.open("rb") as file:
        while chunk := file.read(_SLICE):
            digest.update(chunk)
            done += len(chunk)
            if on_progress is not None:
                on_progress(done, total)
    return digest.hexdigest()


def _parts_of(upload: models.DatasetUpload) -> tuple[str, int, int, set[int]]:
    """The parts the service wants of an upload it is waiting for: what its answer must say then."""
    if not (isinstance(upload.upload_id, str) and isinstance(upload.parts, int) and isinstance(upload.part_size, int)):
        raise ValueError(f"an upload in state {upload.state} without its upload_id, parts and part_size")
    received = set(upload.received) if isinstance(upload.received, list) else set()
    return upload.upload_id, upload.parts, upload.part_size, received


async def upload_dataset(
    client: Client,
    package: Path,
    *,
    name: str,
    sha256: str | None = None,
    options: dict[str, Any] | None = None,
    on_progress: Callable[[UploadProgress], None] | None = None,
    poll_interval: float = 1.5,
    patience: Patience = Patience(),
) -> models.DatasetUpload:
    """Uploads a dataset package (a tar.gz of Harbor task directories) in the four steps of
    /v1/datasets/uploads: begin with its name, size and SHA-256 (the caller's, or hashed here a slice
    at a time), send each part the service has not received yet (an upload begun again resumes),
    complete it, then wait while the service checks and registers it, reading through failures that
    may pass as `patience` says. `options` are the begin request's other fields (description,
    runtime, auto_split). Returns the upload's last state: `ready` with its `result`, or `failed`
    with `error_code` and `invalid_tasks`, as data."""
    report = on_progress or (lambda _: None)
    digest = sha256 or await asyncio.to_thread(sha256_of, package, lambda done, total: report(UploadProgress("hashing", done, total)))
    begin = {**(options or {}), "name": name, "sha256": digest, "size": package.stat().st_size}
    upload = await client.post("/v1/datasets/uploads", json=begin, model=models.DatasetUpload)
    if upload.state == "uploading":
        upload_id, parts, part_size, received = _parts_of(upload)
        done = len(received)
        with package.open("rb") as file:
            for part in range(1, parts + 1):
                report(UploadProgress("sending", done, parts))
                if part in received:
                    continue
                file.seek((part - 1) * part_size)
                await client.put("/v1/datasets/uploads/{upload_id}/parts/{part}", path={"upload_id": upload_id, "part": part}, content=file.read(part_size))
                done += 1
        report(UploadProgress("checking"))
        upload = await client.post("/v1/datasets/uploads/{upload_id}/complete", path={"upload_id": upload_id}, model=models.DatasetUpload)
    if upload.state != "processing":
        return upload
    report(UploadProgress("checking"))
    if not isinstance(upload.upload_id, str):
        raise ValueError("an upload in state processing without its upload_id")
    upload_id = upload.upload_id
    await asyncio.sleep(poll_interval)
    return await read_until(
        lambda: client.get("/v1/datasets/uploads/{upload_id}", path={"upload_id": upload_id}, model=models.DatasetUpload),
        lambda read: read.state != "processing", interval=poll_interval, patience=patience,
    )


async def _chunks(path: Path) -> AsyncIterator[bytes]:
    with path.open("rb") as file:
        while chunk := file.read(_SLICE):
            yield chunk


async def upload_harness_candidate(client: Client, archive: Path) -> models.HarnessCandidate:
    """Store one candidate without creating a named version."""
    return await client.post(
        "/v1/harnesses/candidates", content=_chunks(archive), content_type="application/gzip",
        model=models.HarnessCandidate,
    )


@dataclass(frozen=True)
class DownloadedHarness:
    workspace_id: str
    name: str
    version: int
    sha256: str
    agent: str


async def push_harness_version(
    client: Client,
    name: str,
    archive: Path,
    *,
    base: DownloadedHarness | None,
    agent: str | None = None,
    message: str | None = None,
    portable: bool | None = None,
    source: str | None = None,
    source_repo: str | None = None,
    source_ref: str | None = None,
    source_commit: str | None = None,
    source_subpath: str | None = None,
) -> models.HarnessVersion:
    """Create a name, or push on top of the working copy pulled as `base` (its version, sha256 and
    workspace, which the service checks). With no `agent`, the pulled version's; for a new name, the
    one the files mark (the service refuses one that marks none: harness_driver_required)."""
    if base is not None and base.name != name:
        raise ValueError("the selected harness does not own this working copy")
    query: dict[str, object] = {
        "base_version": 0 if base is None else base.version,
        "base_sha256": None if base is None else base.sha256,
        "base_workspace_id": None if base is None else base.workspace_id,
        "agent": base.agent if agent is None and base is not None else agent,
        "message": message,
    }
    if portable is not None:
        query["portable"] = "true" if portable else "false"
    if source is not None:
        query["source"] = source
    if source_repo is not None:
        query["source_repo"] = source_repo
    if source_ref is not None:
        query["source_ref"] = source_ref
    if source_commit is not None:
        query["source_commit"] = source_commit
    if source_subpath is not None:
        query["source_subpath"] = source_subpath
    return await client.post(
        "/v1/harnesses/{name}/versions", path={"name": name},
        query=query,
        content=_chunks(archive), content_type="application/gzip", model=models.HarnessVersion,
    )


async def download_harness_archive(
    client: Client, name: str, version: str, out_file: Path,
) -> DownloadedHarness:
    """Version `version` (vN, or latest) of harness `name` into `out_file`: the bytes are checked
    against the archive's sha256 before the file is placed. The content digest guards a later push
    of the copy."""
    route = "/v1/harnesses/{name}/versions/{version}/archive"
    path = {"name": name, "version": version}
    response = await client.send("GET", route, path=path, headers={"accept": "application/gzip"}, stream=True)
    try:
        headers = response.headers
        base = DownloadedHarness(
            headers["x-workspace-id"], name, int(headers["x-harness-version"]),
            headers["x-harness-sha256"], headers["x-harness-agent"],
        )
        archive_digest = headers["x-archive-sha256"]
        if (
            not re.fullmatch(r"ws_[A-Za-z0-9_-]+", base.workspace_id) or base.version < 1
            or not re.fullmatch(r"[0-9a-f]{64}", base.sha256) or not re.fullmatch(r"[0-9a-f]{64}", archive_digest)
            or base.agent not in models.StartEvalRunRequestAgentName
            or (version != "latest" and version.removeprefix("v") != str(base.version))
        ):
            raise ValueError("invalid version receipt")
    except (KeyError, ValueError) as exc:
        await response.aclose()
        raise IntegrityError("incomplete harness version receipt", None, None) from exc
    await save_verified(response, out_file, archive_digest, f"harness {name}@v{base.version}", client.url(route, path))
    return base


async def download_plaza_agent_archive(
    client: Client, name: str, version: str, out_file: Path,
) -> DownloadedHarness:
    """Download an immutable public Agent Plaza version tar.gz into `out_file` and verify its sha256."""
    route = "/v1/harnesses/plaza/{name}/versions/{version}/archive"
    path = {"name": name, "version": version}
    response = await client.send("GET", route, path=path, headers={"accept": "application/gzip"}, stream=True)
    try:
        headers = response.headers
        base = DownloadedHarness(
            headers["x-workspace-id"], name, int(headers["x-harness-version"]),
            headers["x-harness-sha256"], headers["x-harness-agent"],
        )
        archive_digest = headers["x-archive-sha256"]
        if (
            base.version < 1
            or not re.fullmatch(r"[0-9a-f]{64}", base.sha256)
            or not re.fullmatch(r"[0-9a-f]{64}", archive_digest)
            or base.agent not in models.StartEvalRunRequestAgentName
        ):
            raise ValueError("invalid plaza archive receipt")
    except (KeyError, ValueError) as exc:
        await response.aclose()
        raise IntegrityError("incomplete plaza agent archive receipt", None, None) from exc
    await save_verified(response, out_file, archive_digest, f"plaza agent {name}@{version}", client.url(route, path))
    return base

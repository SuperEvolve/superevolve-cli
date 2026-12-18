"""Download one draft at the revision named by the manifest, preserving its original bytes."""

from __future__ import annotations

from pathlib import Path

from ._download import save_verified
from .client import Client
from .errors import IntegrityError

DRAFT_TASK = "/v1/jobs/{job_id}/drafts/{task_id}"


async def download_draft_task(client: Client, job_id: str, task_id: str, sha256: str, out_file: Path) -> str:
    """Require the requested strong ETag, then verify every byte before committing the file."""
    path = {"job_id": job_id, "task_id": task_id}
    tag = f'"{sha256}"'
    response = await client.send("GET", DRAFT_TASK, engine="autobench", path=path,
                                 headers={"accept": "application/gzip", "if-match": tag}, stream=True)
    if response.headers.get("etag") != tag:
        await response.aclose()
        raise IntegrityError(f"draft {job_id}/{task_id} did not match the requested revision", sha256, response.headers.get("etag"))
    return await save_verified(response, out_file, sha256, f"draft {job_id}/{task_id}", client.engine_url("autobench", DRAFT_TASK, path))


async def download_version_task(client: Client, version_id: str, task_id: str, sha256: str, out_file: Path) -> str:
    """Download an immutable task identified by a prior comparison."""
    route = "/v1/benchmarks/{name}/tasks/{task_id}/download"
    path = {"name": version_id, "task_id": task_id}
    response = await client.send("GET", route, path=path, headers={"accept": "application/gzip"}, stream=True)
    return await save_verified(response, out_file, sha256, f"benchmark {version_id}/{task_id}", client.url(route, path))

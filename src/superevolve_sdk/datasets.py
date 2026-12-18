"""A version of one of the account's datasets, as a directory to change and push back."""

from __future__ import annotations

from pathlib import Path

from ._download import save_verified
from .client import Client
from .errors import IntegrityError


async def download_dataset(client: Client, name: str, out_file: Path, *, version: int | str | None = None) -> int:
    """Writes a version of one of the account's datasets (GET /v1/datasets/{name}/download, the latest
    unless `version` names one) to `out_file`, streamed through `<out_file>.part`, and returns the
    version's number. It is a tar.gz of the version's tasks, `splits.json` and
    `.superevolve/dataset.json`, the version it came from, which upload_dataset of the unpacked
    directory registers onto only while it is still the latest. The service packs it as it sends
    it, so no digest comes with it: a connection cut or an archive broken off part-way raises
    ApiConnectionError, an answer without its version number IntegrityError, and no file is left."""
    route = "/v1/datasets/{name}/download"
    response = await client.send("GET", route, path={"name": name}, query={} if version is None else {"version": str(version)},
                                 headers={"accept": "application/gzip"}, stream=True)
    number = response.headers.get("x-dataset-version", "")
    if not number.isdigit():
        await response.aclose()
        raise IntegrityError(f"version of dataset {name} came with X-Dataset-Version {number!r}, not a version number", None, None)
    await save_verified(response, out_file, None, f"version {number} of dataset {name}", client.url(route, {"name": name}))
    return int(number)

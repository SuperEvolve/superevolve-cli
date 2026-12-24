"""The binary release of se: a directory that is both the program and the plugin with its skills.

A release is `se-<version>-<system>-<cpu>`, an archive with its SHA-256 beside it, on this
repository's GitHub releases and the same files in a store in China (MIRROR): a download takes the
one that answers this computer sooner, and the other when that one fails. Each is unpacked whole into a directory of its own under `base()`, where the
website's installer puts them too, so a version is replaced by pointing at another directory and
never by writing over the program that runs. `.verified` in it is the digest it was checked against.

What makes a version the one in use is where the agents and the `se` on PATH point: `se agent setup`
(commands/setup.py), which the new version's own program runs.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import platform
import shutil
import sys
import tarfile
import tempfile
import time
import zipfile
from collections.abc import Callable, Mapping
from pathlib import Path

import httpx

from .errors import INTEGRITY, REFUSED, UNAVAILABLE, CliError
from .i18n import _

VERIFIED = ".verified"
SYSTEMS = {"darwin": "macos", "linux": "linux", "win32": "windows"}
CPUS = {"amd64": "x86_64", "x86_64": "x86_64", "aarch64": "arm64", "arm64": "arm64"}
# Where .github/workflows/plugin-binaries.yml puts every release besides GitHub.
MIRROR = "https://superevolve-releases.tos-cn-beijing.volces.com/se"
# How much of the archive each place is timed on, and how long for.
PROBE_BYTES, PROBE_SECONDS = 256 * 1024, 5
# Reaching a place, and each wait for more of the archive (some 40 MB).
TIMEOUT = httpx.Timeout(60, connect=15)
# Told the bytes that came so far, and how many there are when the place says so.
Told = Callable[[int, int | None], None]


def root() -> Path | None:
    """The plugin directory this se runs from, or None when it is not the binary release."""
    if not getattr(sys, "frozen", False):
        return None
    return Path(sys.executable).resolve().parent.parent


def program(directory: Path) -> Path:
    return directory / "bin" / ("se.exe" if sys.platform == "win32" else "se")


def base(home: Path, environ: Mapping[str, str]) -> Path:
    """Where every version is unpacked, as the website's installer has it."""
    if sys.platform == "win32":
        return Path(environ.get("LOCALAPPDATA") or home / "AppData/Local") / "SuperEvolve" / "binary"
    return home / ".local/share/superevolve/binary"


def release(version: str) -> tuple[str, str]:
    """The name of a version's directory on this computer, and of its archive."""
    system, cpu = SYSTEMS.get(sys.platform), CPUS.get(platform.machine().lower())
    if system is None or cpu is None:
        raise CliError("platform_unsupported", _("there is no se release for this system ({system}, {cpu})").format(system=sys.platform, cpu=platform.machine()), REFUSED)
    name = f"se-{version}-{system}-{cpu}"
    return name, name + (".zip" if system == "windows" else ".tar.gz")


def _failed(url: str, reason: object) -> CliError:
    return CliError("update_failed", _("could not download {url}: {reason}").format(url=url, reason=reason), UNAVAILABLE)


async def _fetch(client: httpx.AsyncClient, url: str, into: Path, told: Told | None = None) -> str:
    """Saves what `url` answers and gives its SHA-256."""
    digest = hashlib.sha256()
    try:
        async with client.stream("GET", url) as answer:
            if answer.status_code != 200:
                raise _failed(url, f"HTTP {answer.status_code}")
            size, got = answer.headers.get("content-length", ""), 0
            with into.open("wb") as file:
                async for part in answer.aiter_bytes():
                    digest.update(part)
                    file.write(part)
                    got += len(part)
                    if told is not None:
                        told(got, int(size) if size.isdecimal() else None)
    except httpx.HTTPError as error:
        raise _failed(url, str(error) or type(error).__name__) from error
    return digest.hexdigest()


async def _time(client: httpx.AsyncClient, url: str) -> float:
    """How long the first PROBE_BYTES of `url` take; infinity when they do not come."""
    started, got = time.monotonic(), 0
    try:
        async with asyncio.timeout(PROBE_SECONDS), client.stream("GET", url, headers={"Range": f"bytes=0-{PROBE_BYTES - 1}"}) as answer:
            if answer.status_code not in (200, 206):
                return float("inf")
            async for part in answer.aiter_bytes():
                got += len(part)
                if got >= PROBE_BYTES:
                    break
    except (httpx.HTTPError, TimeoutError):
        return float("inf")
    return time.monotonic() - started


async def _fetch_checked(client: httpx.AsyncClient, url: str, archive: Path, told: Told | None) -> str:
    """Saves the archive at `url` and gives its SHA-256, the one published beside it."""
    said = archive.with_name("sha256")
    await _fetch(client, url + ".sha256", said)
    digest = await _fetch(client, url, archive, told)
    if said.read_text(encoding="utf-8", errors="replace").split() != [digest, archive.name]:
        raise CliError("digest_mismatch", _("{url} does not have the SHA-256 published with it: nothing was installed").format(url=url), INTEGRITY)
    return digest


async def _fetch_any(client: httpx.AsyncClient, urls: list[str], archive: Path, told: Told | None) -> str:
    """The same from the place that answers sooner, then from the next when that one fails."""
    times = await asyncio.gather(*(_time(client, url) for url in urls))
    failed: CliError | None = None
    for _took, url in sorted(zip(times, urls, strict=True), key=lambda pair: pair[0]):
        try:
            return await _fetch_checked(client, url, archive, told)
        except CliError as error:
            failed = failed or error
    assert failed is not None
    raise failed


def _unpack(archive: Path, into: Path) -> None:
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as packed:
            packed.extractall(into)
    else:
        with tarfile.open(archive) as packed:
            packed.extractall(into, filter="data")


async def download(version: str, source: str, into: Path, transport: httpx.AsyncBaseTransport | None = None, told: Told | None = None) -> Path:
    """The directory of that version in `into`, downloaded from MIRROR or the releases of `source` and checked
    against its SHA-256 unless it is there already. It appears whole or not at all."""
    name, archive_name = release(version)
    directory = into / name
    if (directory / VERIFIED).is_file() and program(directory).is_file():
        return directory
    into.mkdir(parents=True, exist_ok=True)
    urls = [f"https://github.com/{source}/releases/download/v{version}/{archive_name}", f"{MIRROR}/v{version}/{archive_name}"]
    with tempfile.TemporaryDirectory(prefix=".update.", dir=into) as scratch:
        archive = Path(scratch) / archive_name
        async with httpx.AsyncClient(follow_redirects=True, timeout=TIMEOUT, transport=transport) as client:
            digest = await _fetch_any(client, urls, archive, told)
        unpacked = Path(scratch) / "unpacked"
        try:
            _unpack(archive, unpacked)
        except (tarfile.TarError, zipfile.BadZipFile, OSError) as error:
            raise CliError("update_failed", _("cannot unpack {path}: {error}").format(path=archive_name, error=error), UNAVAILABLE) from error
        if not program(unpacked / name).is_file() or not (unpacked / name / "plugin.json").is_file():
            raise CliError("update_failed", _("{path} is not an se release").format(path=archive_name), UNAVAILABLE)
        (unpacked / name / VERIFIED).write_text(digest + "\n", encoding="ascii")
        if directory.exists():
            # Left without its mark by something other than se, so nothing says what is in it.
            shutil.rmtree(directory)
        os.replace(unpacked / name, directory)
    return directory

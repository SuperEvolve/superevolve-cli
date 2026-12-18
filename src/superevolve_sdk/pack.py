"""A local directory as a package: a tar.gz on disk."""

from __future__ import annotations

import gzip
import shutil
import stat
import tarfile
import tempfile
from pathlib import Path


def _entries(root: Path) -> list[Path]:
    found: list[Path] = []
    for path in sorted(root.iterdir()):
        if path.name.casefold() == ".git":
            continue
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode):
            found.append(path)
            found.extend(_entries(path))
        elif stat.S_ISREG(mode):
            found.append(path)
        else:
            raise ValueError(f"{path}: neither a file nor a directory (a package holds only those)")
    return found


def pack_directory(directory: Path, out_file: Path | None = None) -> Path:
    """Packs `directory` into a tar.gz (its contents at the top, each file streamed from disk,
    executable bits kept) written to `out_file`, or to a new temporary directory, for upload_dataset
    or upload_harness_candidate. The caller removes the file when done. A directory holding something other
    than files and directories is refused (ValueError) before anything is written; a failure while
    writing leaves nothing behind."""
    entries = _entries(directory)
    made = None if out_file is not None else Path(tempfile.mkdtemp(prefix="superevolve-pack-"))
    target = out_file or made / "package.tar.gz"
    try:
        # Repacking after a lost receipt must reproduce the same bytes, regardless of staging path and time.
        with target.open("wb") as out, gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as compressed, tarfile.open(fileobj=compressed, mode="w") as archive:
            for path in entries:
                info = archive.gettarinfo(str(path), arcname=path.relative_to(directory).as_posix())
                info.uid = info.gid = info.mtime = 0
                info.uname = info.gname = ""
                if info.isdir():
                    info.mode = 0o755
                    archive.addfile(info)
                else:
                    info.mode = 0o755 if path.stat().st_mode & 0o111 else 0o644
                    with path.open("rb") as file:
                        archive.addfile(info, file)
    except BaseException as error:
        try:
            if made is not None:
                shutil.rmtree(made)
            else:
                target.unlink(missing_ok=True)
        except OSError as cleanup:
            error.add_note(f"{made or target} could not be removed: {cleanup}")
        raise
    return target

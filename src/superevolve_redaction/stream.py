"""A file as lines of text: zstd undone when the file is zstd (Codex keeps older sessions so), UTF-8
read strictly, so what is not text is refused rather than redacted half-blind (js/stream.ts does the same)."""

from __future__ import annotations

import contextlib
import io
from collections.abc import Buffer, Iterator
from pathlib import Path
from typing import BinaryIO

import zstandard

from .errors import RedactionError

ZSTD_MAGIC = b"\x28\xb5\x2f\xfd"
_CHUNK = 1 << 20


class _ZstdFrames(io.RawIOBase):
    """The decompressed bytes of each zstd frame in `raw`, one after another. A file that ends inside a
    frame is `trajectory_zstd_invalid`: zstandard's own stream reader would end early without a word."""

    def __init__(self, raw: BinaryIO) -> None:
        super().__init__()
        self._raw = raw
        self._decompressor = zstandard.ZstdDecompressor()
        self._frame = self._decompressor.decompressobj()
        self._started = False
        self._out = memoryview(b"")

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: Buffer, /) -> int:
        target = memoryview(buffer).cast("B")
        while not self._out:
            data = self._raw.read(_CHUNK)
            if not data:
                if self._started and not self._frame.eof:
                    raise RedactionError("trajectory_zstd_invalid", "the zstd data ends inside a frame: the file is cut short")
                return 0
            self._out = memoryview(self._decompress(data))
        size = min(len(target), len(self._out))
        target[:size] = self._out[:size]
        self._out = self._out[size:]
        return size

    def _decompress(self, data: bytes) -> bytes:
        pieces = []
        while data:
            self._started = True
            try:
                pieces.append(self._frame.decompress(data))
            except zstandard.ZstdError as error:
                raise RedactionError("trajectory_zstd_invalid", f"the zstd data cannot be decompressed ({error})") from error
            if not self._frame.eof:
                break
            # A frame ended: the bytes after it start the next one.
            data = self._frame.unused_data
            self._frame = self._decompressor.decompressobj()
            self._started = False
        return b"".join(pieces)


@contextlib.contextmanager
def open_source(path: Path) -> Iterator[tuple[BinaryIO, bool]]:
    """The file's bytes, decompressed when it is zstd, and whether it was."""
    with path.open("rb") as raw:
        compressed = raw.read(len(ZSTD_MAGIC)) == ZSTD_MAGIC
        raw.seek(0)
        if not compressed:
            yield raw, False
            return
        with io.BufferedReader(_ZstdFrames(raw), buffer_size=_CHUNK) as reader:
            yield reader, True


def read_lines(source: BinaryIO) -> Iterator[tuple[str, str]]:
    """Each line of the UTF-8 text in `source`: its text, and its line ending ("\\n", or "" for a
    last line without one). A byte that is not UTF-8, or a NUL, is `trajectory_not_text`."""
    reader = io.TextIOWrapper(source, encoding="utf-8", errors="strict", newline="\n")
    try:
        for number, line in enumerate(reader, start=1):
            body, ending = (line[:-1], "\n") if line.endswith("\n") else (line, "")
            if "\x00" in body:
                raise RedactionError("trajectory_not_text", f"line {number} holds a NUL character: this is not a text file")
            yield body, ending
    except UnicodeDecodeError as error:
        raise RedactionError("trajectory_not_text", f"the file is not UTF-8 text ({error.reason} at byte {error.start} of a read)") from error
    finally:
        # The caller owns `source`: leave it open.
        reader.detach()

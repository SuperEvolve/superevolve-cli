"""The beginning of a NumPy file as a table of text. Read by hand: loading one may run what is pickled in it."""

from __future__ import annotations

import ast
import csv
import io
import math
import struct
import zipfile
from pathlib import Path

ROWS, COLUMNS = 20, 6
MOST = 64 << 20
NUMBERS = {"f2": "e", "f4": "f", "f8": "d", "i1": "b", "i2": "h", "i4": "i", "i8": "q", "u1": "B", "u2": "H", "u4": "I", "u8": "Q", "b1": "?"}


class _Array:
    def __init__(self, data: bytes) -> None:
        if data[:6] != b"\x93NUMPY":
            raise ValueError("not an array")
        wide = 4 if data[6] > 1 else 2
        start = 8 + wide
        length = int.from_bytes(data[8:start], "little")
        told = ast.literal_eval(data[start:start + length].decode("latin1"))
        self.data, self.start, self.shape, self.fortran, self.type = data, start + length, told["shape"], told["fortran_order"], told["descr"]
        if not isinstance(self.type, str) or not all(isinstance(n, int) and n >= 0 for n in self.shape):
            raise ValueError("an array of records")

    def __len__(self) -> int:
        return math.prod(self.shape)

    def at(self, *index: int) -> str:
        flat, step = 0, 1
        for size, one in zip(self.shape, index, strict=True) if self.fortran else zip(self.shape[::-1], index[::-1], strict=True):
            flat, step = flat + one * step, step * size
        order, kind, size = ">" if self.type[0] == ">" else "<", self.type[1:], int(self.type[2:])
        if kind[0] == "U":
            return self._bytes(flat, size * 4).decode("utf-32-" + ("be" if order == ">" else "le")).rstrip("\0")
        if kind[0] == "S":
            return self._bytes(flat, size).rstrip(b"\0").decode("utf-8", "replace")
        if kind[0] == "c":
            real, imaginary = struct.unpack(order + NUMBERS[f"f{size // 2}"] * 2, self._bytes(flat, size))
            return f"{real:.6g}{imaginary:+.6g}i"
        value = struct.unpack(order + NUMBERS[kind], self._bytes(flat, size))[0]
        return f"{value:.6g}" if isinstance(value, float) else str(value)

    def _bytes(self, flat: int, size: int) -> bytes:
        found = self.data[self.start + flat * size:self.start + (flat + 1) * size]
        if len(found) != size:
            raise ValueError("cut short")
        return found

    @property
    def size(self) -> str:
        return " × ".join(map(str, self.shape)) or "1"


def _written(rows: list[list[str]]) -> str:
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()


def _table(one: _Array) -> str:
    """The last two dimensions; of an array with more, the first slice."""
    if not one.shape:
        return _written([["1"], [one.at()]])
    if len(one.shape) == 1:
        return _written([[one.size, ""], *([str(i), one.at(i)] for i in range(min(one.shape[0], ROWS)))])
    before, (rows, columns) = (0,) * (len(one.shape) - 2), one.shape[-2:]
    if not len(one):
        return _written([[one.size]])
    shown = range(min(columns, COLUMNS))
    return _written([[one.size, *map(str, shown)], *([str(i), *(one.at(*before, i, j) for j in shown)] for i in range(min(rows, ROWS)))])


def table_of(path: Path) -> str | None:
    """None for a file that is not one, is too large or holds objects."""
    try:
        if path.suffix.lower() == ".npy":
            return _table(_Array(path.read_bytes())) if path.stat().st_size <= MOST else None
        if path.suffix.lower() != ".npz":
            return None
        rows = [["", "", ""]]
        with zipfile.ZipFile(path) as kept:
            if sum(one.file_size for one in kept.infolist()) > MOST:
                return None
            for name in kept.namelist()[:ROWS]:
                one = _Array(kept.read(name))
                flat = [one.at(*(0,) * (len(one.shape) - 1), i) for i in range(min(one.shape[-1], COLUMNS))] if one.shape and len(one) else [one.at()] if not one.shape else []
                rows.append([name.removesuffix(".npy"), one.size, "  ".join(flat)])
        return _written(rows)
    except (OSError, ValueError, KeyError, TypeError, SyntaxError, IndexError, struct.error, zipfile.BadZipFile, NotImplementedError, RuntimeError):
        return None

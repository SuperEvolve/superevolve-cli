"""Importing an agent's trajectory a member brought in (se trajectory import): redacted again with the
rule file the browser ran, its format told from what it holds, converted to ATIF by `supereval-to-atif`
(preinstalled, in an environment of its own, in SuperEvolve's cloud sandboxes) when it is one the
converter knows, and stored as one directory under the trajectories directory.

Every line is redacted before anything else reads it. The file's own placeholders (the browser's pass)
set where numbering goes on, so a value found now never takes a number the file already uses. What the
converter writes (into a local temporary directory, never the member's files) is redacted once more: it
can put together text from several records. The file's name and whatever the converter says are
redacted too before they are stored or shown.
"""

from __future__ import annotations

import itertools
import json
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from superevolve_redaction import (
    Choices,
    RedactionError,
    Redactor,
    RuleSet,
    existing_placeholders,
    open_source,
    read_lines,
)

from .errors import BUG, USAGE, CliError, invalid_input
from .i18n import _, ngettext

CONVERTER = "supereval-to-atif"
# What the converter gets of the environment: it needs no key or address, and is given none.
_CONVERTER_ENV = ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR")
# The record types that tell a format by its lines (the first of them decides).
CODEX_TYPES = frozenset({"session_meta", "response_item", "turn_context", "event_msg"})
CLAUDE_CODE_TYPES = frozenset({"user", "assistant"})
# What may not be in a directory name: a path separator, a control character, a mark that turns text around.
_UNSAFE = re.compile("[/\\\\\x00-\x1f\x7f-\x9f\u200e\u200f\u202a-\u202e\u2066-\u2069]")
_NAME_BYTES = 120
# The suffix the redacted original keeps: a plain extension, else none.
_SUFFIX = re.compile(r"\.[A-Za-z0-9]{1,16}")


@dataclass(frozen=True)
class Request:
    path: Path
    name: str
    choices: Choices
    words: tuple[str, ...]
    # Values of .env lines in the words too short to be words alone (their whole lines still are).
    short_env_values: int
    into: Path
    environ: dict[str, str]


class _Detector:
    """Tells the format from the redacted lines as they go by, reading each only while it is undecided."""

    def __init__(self) -> None:
        self.source: str | None = None
        self.lines = 0
        self.first: Any = None
        self.first_is_object = False
        self.opens_object = False

    def see(self, line: str) -> None:
        if self.source is not None or not line.strip():
            return
        self.lines += 1
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            record = None
        if self.lines == 1:
            self.first, self.first_is_object, self.opens_object = record, isinstance(record, dict), line.lstrip().startswith("{")
            if self.first_is_object and record.get("type") == "session" and record.get("version") == 4:
                self.source = "dsh"
                return
        if not isinstance(record, dict):
            return
        kind = record.get("type")
        if kind in CODEX_TYPES and isinstance(record.get("payload"), dict):
            self.source = "codex"
        elif kind in CLAUDE_CODE_TYPES and isinstance(record.get("message"), dict) and isinstance(record.get("sessionId"), str) and isinstance(record.get("uuid"), str):
            self.source = "claude-code"

    def result(self, staged: Path) -> str:
        """The format: one the lines told, else ATIF for a single JSON document naming an ATIF schema, else text."""
        if self.source is not None:
            return self.source
        if self.lines == 1 and self.first_is_object:
            document = self.first
        elif self.lines > 1 and self.opens_object and not self.first_is_object:
            # A JSON document over several lines (ATIF as Harbor writes it) is read whole.
            try:
                document = json.loads(staged.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return "text"
        else:
            return "text"
        schema = document.get("schema_version") if isinstance(document, dict) else None
        return "atif" if isinstance(schema, str) and schema.startswith("ATIF-v") else "text"


def safe_name(name: str) -> str:
    """The file's name as the last part of a directory name: no separator or control character, no
    leading dot, at most 120 bytes of UTF-8."""
    cleaned = _UNSAFE.sub("_", name.removesuffix(".zst")).lstrip(". ")
    if not cleaned:
        raise invalid_input(_("the file name {name} has nothing left once the characters a directory name cannot hold are taken out: give a name with --name").format(name=repr(name)))
    return cleaned.encode("utf-8")[:_NAME_BYTES].decode("utf-8", errors="ignore")


def _redact_file(request: Request, rules: RuleSet, staged: Path) -> tuple[Redactor, _Detector, dict[str, Any]]:
    """The input redacted into `staged`, line by line, its format told on the way."""
    with open_source(request.path) as (source, _compressed):
        before = existing_placeholders((body for body, _ending in read_lines(source)), rules)
    redactor = Redactor(rules=rules, choices=request.choices, words=request.words, numbering=before.numbers)
    detector = _Detector()
    with open_source(request.path) as (source, compressed), staged.open("w", encoding="utf-8", newline="") as out:
        for body, ending in read_lines(source):
            line = redactor.redact_line(body)
            detector.see(line)
            out.write(line + ending)
    if detector.lines == 0:
        raise CliError("trajectory_empty", _("{path} has no content").format(path=request.path), USAGE)
    input_ = {"bytes": request.path.stat().st_size, "zstd": compressed, "lines": redactor.lines, "placeholders": dict(sorted(before.counts.items()))}
    return redactor, detector, input_


# What the converter prints: its result keys and their types, on success and on a file it cannot convert.
_SUCCESS = {"ok": bool, "format": str, "harbor_version": str, "steps": int, "agent": dict, "bad_lines": int, "dropped": dict, "duplicates": int, "left_out": dict}
_REFUSAL = {"ok": bool, "code": str, "message": str}


def _shaped(result: Any, shape: dict[str, type], ok: bool) -> bool:
    return isinstance(result, dict) and set(result) == set(shape) and result["ok"] is ok and all(
        isinstance(result[key], kind) and not (kind is int and isinstance(result[key], bool)) for key, kind in shape.items())


def _convert(request: Request, redactor: Redactor, source: str, staged: Path, converted: Path) -> dict[str, Any]:
    """The converter's result: {"ok": true, ...}, or {"ok": false, "code", "message"} for a file it cannot
    convert (exit 1). Anything else it does is `trajectory_converter_failed`, with what it said redacted."""
    found = shutil.which(CONVERTER, path=request.environ.get("PATH"))
    if found is None:
        # Not a fault of se: the converter (Harbor's, from super-eval) ships only in SuperEvolve's cloud sandboxes.
        raise CliError("trajectory_converter_missing", _(
            "turning a {source} trajectory into ATIF is only available in the cloud: run se trajectory import in a SuperEvolve sandbox, "
            "where {converter} is preinstalled (it is not on this computer's PATH)").format(converter=CONVERTER, source=source), USAGE)
    environ = {name: request.environ[name] for name in _CONVERTER_ENV if name in request.environ}
    try:
        ran = subprocess.run([found, source, str(staged), str(converted)], capture_output=True, text=True, encoding="utf-8", errors="replace", env=environ, check=False)
    except OSError as error:
        raise CliError("trajectory_converter_failed", _("{converter} ({path}) could not start: {error}").format(converter=CONVERTER, path=found, error=error), BUG) from error
    said = redactor.redact_text(f"stdout: {ran.stdout[-500:]!r} stderr: {ran.stderr[-2000:]}")
    if ran.returncode < 0:
        # Harbor holds the whole session in memory (about 4.5 times the file), so a kill is most often the memory running out.
        raise CliError("trajectory_converter_failed", _("{converter} was killed by signal {signal} (9 most often means it ran out of memory): {output}").format(converter=CONVERTER, signal=-ran.returncode, output=said), BUG)
    try:
        result = json.loads(ran.stdout)
    except json.JSONDecodeError as error:
        raise CliError("trajectory_converter_failed", _("{converter} exited with {code}, and what it printed is not one JSON document: {output}").format(converter=CONVERTER, code=ran.returncode, output=said), BUG) from error
    if not ((ran.returncode == 0 and _shaped(result, _SUCCESS, True)) or (ran.returncode == 1 and _shaped(result, _REFUSAL, False))):
        raise CliError("trajectory_converter_failed", _("{converter} exited with {code}, and what it printed is not the agreed result: {output}").format(converter=CONVERTER, code=ran.returncode, output=said), BUG)
    if result["ok"] and not converted.is_file():
        raise CliError("trajectory_converter_failed", _("{converter} said it converted the file but wrote no {file}: {output}").format(converter=CONVERTER, file=converted.name, output=said), BUG)
    return result


def _redact_again(redactor: Redactor, rules: RuleSet, request: Request, converted: Path, target: Path) -> dict[str, int]:
    """What the converter wrote, redacted once more into `target`; numbering goes on from the pass before."""
    again = Redactor(rules=rules, choices=request.choices, words=request.words, numbering=redactor.next_numbers())
    with converted.open("rb") as raw, target.open("w", encoding="utf-8", newline="") as out:
        for body, ending in read_lines(raw):
            out.write(again.redact_line(body) + ending)
    converted.unlink()
    return dict(sorted(again.found.items()))


def _place(work: Path, into: Path, stamp: str, source: str, name: str) -> Path:
    """The work directory renamed to `<stamp>-<source>-<name>`, with -2, -3, ... when that is taken."""
    base = f"{stamp}-{source}-{name}"
    target = next(path for path in itertools.chain([into / base], (into / f"{base}-{number}" for number in itertools.count(2))) if not path.exists())
    work.rename(target)
    return target


def _layout(request: Request, rules: RuleSet, work: Path) -> tuple[str, str, dict[str, Any]]:
    """The import's files in `work`, the name its directory takes, and its import.json (without the time)."""
    staged = work / ".redacted"
    redactor, detector, input_ = _redact_file(request, rules, staged)
    source = detector.result(staged)
    name = redactor.redact_text(request.name)
    redaction: dict[str, Any] = {**redactor.summary(), "short_env_values": request.short_env_values, "after_conversion": None}
    record: dict[str, Any] = {"source": source, "name": name, "input": input_, "conversion": None, "error": None, "redaction": redaction}
    if source != "text":
        with tempfile.TemporaryDirectory(prefix="se-trajectory-") as scratch:
            converted = Path(scratch) / "converted.json"
            result = _convert(request, redactor, source, staged, converted)
            if result["ok"]:
                redaction["after_conversion"] = _redact_again(redactor, rules, request, converted, work / "trajectory.json")
        if result["ok"]:
            staged.unlink()
            conversion = {key: value for key, value in result.items() if key not in ("ok", "format")}
            degraded = conversion["bad_lines"] > 0 or bool(conversion["left_out"])
            return source, name, {"status": "degraded" if degraded else "written", **record, "conversion": conversion, "files": ["trajectory.json", "import.json"]}
        message = redactor.redact_text(result["message"])
        if result["code"] != "atif_invalid":
            raise CliError("trajectory_conversion_failed", _("the {source} trajectory cannot be converted to ATIF: {message}").format(source=source, message=message), USAGE, extra={"converter_code": result["code"]})
        record["error"] = {"code": result["code"], "message": message}
    # Taken before safe_name cuts the name to its byte limit, which could cut the suffix short.
    suffix = Path(name.removesuffix(".zst")).suffix
    original = "original.redacted" + (suffix if _SUFFIX.fullmatch(suffix) else "")
    staged.rename(work / original)
    return source, name, {"status": "unconverted", **record, "files": [original, "import.json"]}


def import_trajectory(request: Request, rules: RuleSet, now: datetime) -> dict[str, Any]:
    """The import, written under `request.into`: its import.json, with `path`, the directory it is in."""
    try:
        request.into.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix=".importing-", dir=request.into))
    except OSError as error:
        raise CliError("trajectories_unwritable", _("cannot write to {path}: {error}").format(path=request.into, error=error), USAGE) from error
    try:
        source, name, record = _layout(request, rules, work)
        record = {**record, "imported_at": now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}
        (work / "import.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.chmod(work, 0o755)
        path = _place(work, request.into, now.astimezone(UTC).strftime("%Y%m%d-%H%M%S"), source, safe_name(name))
    except RedactionError as error:
        _remove(work, error)
        raise from_redaction(error) from error
    except OSError as error:
        # The input was opened once before this started and the converter's failures carry their own
        # code; what fails now is writing the import, under `into` or in the temporary directory.
        _remove(work, error)
        raise CliError("trajectories_unwritable", _("cannot write the imported files: {error}").format(error=error), USAGE) from error
    except BaseException as error:
        _remove(work, error)
        raise
    return {"path": str(path), **record}


def from_redaction(error: RedactionError) -> CliError:
    """The redaction's own error with its code: a rule file that does not hold is a fault in se (exit 70),
    the rest are the input's or the command line's (exit 2)."""
    return CliError(error.code, error.message, BUG if error.code == "redaction_rules_invalid" else USAGE)


def _remove(work: Path, error: BaseException) -> None:
    """The work directory of a failed import removed; a failure to remove it is noted on the error."""
    try:
        shutil.rmtree(work)
    except OSError as cleanup:
        error.add_note(f"the work directory {work} could not be removed: {cleanup}")


def lines_of(record: dict[str, Any]) -> Iterator[str]:
    """What a person reads of an import."""
    conversion = record["conversion"]
    status = {"written": _("converted to ATIF"), "degraded": _("converted to ATIF, with some records left out"),
              "unconverted": _("not converted; the redacted original is stored")}[record["status"]]
    steps = "" if conversion is None else ngettext(", {count} step", ", {count} steps", conversion["steps"]).format(count=conversion["steps"])
    yield _("Imported {path}: {status} ({source}{steps})").format(path=record["path"], status=status, source=record["source"], steps=steps)
    if record["error"]:
        yield _("  Not converted: {message} ({code})").format(message=record["error"]["message"][:300], code=record["error"]["code"])
    if conversion and conversion["bad_lines"]:
        yield _("  Lines that could not be parsed: {count}").format(count=conversion["bad_lines"])
    if conversion and conversion["left_out"]:
        yield _("  Left out: {items}").format(items=_(", ").join(f"{code} {count}" for code, count in conversion["left_out"].items()))
    removed = {category: counts["found"] for category, counts in record["redaction"]["categories"].items() if counts["found"]}
    if removed:
        yield _("  This pass also removed: {items}").format(items=_(", ").join(f"{category} {count}" for category, count in removed.items()))
    short = record["redaction"]["short_env_values"]
    if short:
        yield ngettext("  {count} .env value in --words is too short to be a word alone (its whole line is still removed as a word)",
                       "  {count} .env values in --words are too short to be words alone (their whole lines are still removed as words)", short).format(count=short)

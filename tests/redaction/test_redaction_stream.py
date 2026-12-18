"""Reading a file as lines (zstd, strict UTF-8), the rule file's checks, and what a pass reports."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import zstandard

from superevolve_redaction import RedactionError, Redactor, default_choices, existing_placeholders, load_rules, open_source, parse_rules, read_lines

TEXT = '{"cwd":"/Users/alice/p"}\r\nmail bob@corp-mail.test\n\nlast line without an ending'


def lines_of(path: Path) -> tuple[list[tuple[str, str]], bool]:
    with open_source(path) as (source, compressed):
        return list(read_lines(source)), compressed


def test_lines_keep_their_endings(tmp_path: Path) -> None:
    path = tmp_path / "a.jsonl"
    path.write_bytes(TEXT.encode())
    lines, compressed = lines_of(path)
    assert not compressed
    assert lines == [('{"cwd":"/Users/alice/p"}\r', "\n"), ("mail bob@corp-mail.test", "\n"), ("", "\n"), ("last line without an ending", "")]
    assert "".join(body + ending for body, ending in lines) == TEXT


def test_zstd_is_undone_frame_after_frame(tmp_path: Path) -> None:
    half = len(TEXT) // 2
    path = tmp_path / "a.jsonl.zst"
    path.write_bytes(zstandard.ZstdCompressor().compress(TEXT[:half].encode()) + zstandard.ZstdCompressor().compress(TEXT[half:].encode()))
    lines, compressed = lines_of(path)
    assert compressed
    assert "".join(body + ending for body, ending in lines) == TEXT


def test_zstd_cut_short_is_an_error(tmp_path: Path) -> None:
    data = "".join(f'{{"n":{number},"t":"line {number} of many"}}\n' for number in range(20000)).encode()
    compressed = zstandard.ZstdCompressor().compress(data)
    path = tmp_path / "cut.jsonl.zst"
    path.write_bytes(compressed[: len(compressed) // 2])
    with pytest.raises(RedactionError) as raised:
        lines_of(path)
    assert raised.value.code == "trajectory_zstd_invalid"


def test_zstd_magic_then_garbage_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "bad.zst"
    path.write_bytes(b"\x28\xb5\x2f\xfd" + b"not zstd at all" * 10)
    with pytest.raises(RedactionError) as raised:
        lines_of(path)
    assert raised.value.code == "trajectory_zstd_invalid"


@pytest.mark.parametrize("data", [b"ok\n\xff\xfe broken\n", b"ok\nhas a \x00 NUL\n", b"\x89PNG\r\n\x1a\n\x00\x00"])
def test_what_is_not_text_is_refused(tmp_path: Path, data: bytes) -> None:
    path = tmp_path / "x.bin"
    path.write_bytes(data)
    with pytest.raises(RedactionError) as raised:
        lines_of(path)
    assert raised.value.code == "trajectory_not_text"


def rule_file(**changes: object) -> str:
    raw = json.loads((Path(__file__).parents[2] / "src/superevolve_redaction/rules.json").read_text(encoding="utf-8"))
    first = {**raw["rules"][0], **changes}
    return json.dumps({**raw, "rules": [first, *raw["rules"][1:]]})


@pytest.mark.parametrize("changes", [{"regex": "(unclosed"}, {"group": 3}, {"category": "nope"}, {"keywords": ["Upper"]}, {"keywords": ["ſ"]}, {"extra": 1}, {"target": "both"},
                                     {"target": "json_key"}, {"value": "^x$"}])
def test_a_bad_rule_file_is_refused(changes: dict[str, object]) -> None:
    with pytest.raises(RedactionError) as raised:
        parse_rules(rule_file(**changes))
    assert raised.value.code == "redaction_rules_invalid"


def test_a_rule_that_matches_nothing_is_an_error() -> None:
    rules = parse_rules(rule_file(regex="x*", keywords=[]))
    with pytest.raises(RedactionError) as raised:
        Redactor(rules=rules, choices=default_choices(), words=(), numbering={}).redact_line("abc")
    assert raised.value.code == "redaction_rules_invalid"


def test_existing_placeholders_set_where_numbering_goes_on() -> None:
    rules = load_rules()
    existing = existing_placeholders(["[已脱敏:email#2] x [已脱敏:email#1]", "[已脱敏:phone#7]"], rules)
    assert existing.numbers == {"email": 2, "phone": 7}
    assert existing.counts == {"email": 2, "phone": 1}
    red = Redactor(rules=rules, choices=default_choices(), words=(), numbering=existing.numbers)
    assert red.redact_line("carol@corp-mail.test") == "[已脱敏:email#3]"


def test_summary_counts_by_category_and_never_holds_a_value() -> None:
    red = Redactor(rules=load_rules(), choices=default_choices(), words=("Project Falcon",), numbering={})
    red.redact_line('{"cwd":"/Users/alice/p","to":"bob@corp-mail.test","t":"Project Falcon"}')
    summary = red.summary()
    assert summary["categories"]["email"] == {"enabled": True, "found": 1, "kept": 0}
    assert summary["categories"]["word"] == {"enabled": True, "found": 1, "kept": 0}
    assert summary["categories"]["path_user"] == {"enabled": True, "found": 1, "kept": 0}
    assert summary["categories"]["ip"] == {"enabled": True, "found": 0, "kept": 0}
    assert summary["rules"] == {"email": 1, "path-user": 1, "word": 1}
    assert summary["words"] == 1
    assert "bob@" not in json.dumps(summary) and "Falcon" not in json.dumps(summary)


def test_a_json_string_of_many_mb_or_of_millions_of_escapes_is_read_by_the_decoder() -> None:
    red = Redactor(rules=load_rules(), choices=default_choices(), words=(), numbering={})
    long = "A" * 9_000_000
    assert red.redact_line(f'{{"data":"{long} alice@corp-mail.test"}}') == f'{{"data":"{long} [已脱敏:email#1]"}}'
    escapes = '{"data":"' + "\\n" * 2_000_000 + 'x"}'
    assert red.redact_line(escapes) == escapes


def test_a_line_that_would_be_read_again_and_again_is_read_once() -> None:
    red = Redactor(rules=load_rules(), choices=default_choices(), words=(), numbering={})
    # A string that never closes: a quote after its start is inside it, so none starts a string again.
    unclosed = 'log: "' + '\\"a' * 300_000
    assert red.redact_line(unclosed) == unclosed
    # Many values in one string: each match checked against the placeholders before it by halves.
    pairs = "".join(f"u{n}@corp-mail.test 1381234{n % 10_000:04d} " for n in range(40_000))
    red.redact_line(json.dumps({"c": pairs}))
    assert (red.found["email"], red.found["cn-mobile"]) == (40_000, 40_000)

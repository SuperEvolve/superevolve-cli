"""The shared cases of samples.json, which js/samples.test.ts runs on the JS side."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from superevolve_redaction import RedactionError, Redactor, default_choices, load_rules, parse_choices, variants, words_from_text

SAMPLES = json.loads((Path(__file__).parent / "samples.json").read_text(encoding="utf-8"))
CUT = SAMPLES["cut"]


def uncut(value: Any) -> Any:
    if isinstance(value, str):
        return value.replace(CUT, "")
    if isinstance(value, list):
        return [uncut(item) for item in value]
    if isinstance(value, dict):
        return {key: uncut(item) for key, item in value.items()}
    return value


def redactor(case: dict[str, Any]) -> Redactor:
    rules = load_rules()
    choices = parse_choices(uncut(case["choices"]), rules) if "choices" in case else default_choices()
    return Redactor(rules=rules, choices=choices, words=tuple(case.get("words", ())), numbering=dict(case.get("numbering", {})))


@pytest.mark.parametrize("case", SAMPLES["lines"], ids=lambda case: case["name"])
def test_lines(case: dict[str, Any]) -> None:
    red = redactor(case)
    assert [red.redact_line(line) for line in uncut(case["in"])] == uncut(case["out"])
    assert dict(red.found) == case["found"]
    assert dict(red.kept) == case.get("kept", {})


@pytest.mark.parametrize("case", SAMPLES["lines"], ids=lambda case: case["name"])
def test_a_second_pass_changes_nothing(case: dict[str, Any]) -> None:
    """The cloud computer redacts what the browser redacted: it must find nothing more to remove."""
    first = redactor(case)
    once = [first.redact_line(line) for line in uncut(case["in"])]
    second = redactor(case)
    assert [second.redact_line(line) for line in once] == once
    assert dict(second.found) == {}


@pytest.mark.parametrize("case", SAMPLES["words"], ids=lambda case: repr(case["text"][:20]))
def test_words(case: dict[str, Any]) -> None:
    settings = load_rules().words
    if "error" in case:
        with pytest.raises(RedactionError) as raised:
            words_from_text(case["text"], settings)
        assert raised.value.code == case["error"]
        return
    found = words_from_text(case["text"], settings)
    assert list(found.words) == case["words"]
    assert found.short_env_values == case["short_env_values"]


@pytest.mark.parametrize("case", SAMPLES["variants"], ids=lambda case: case["word"])
def test_variants(case: dict[str, Any]) -> None:
    assert list(variants(case["word"], load_rules().words)) == case["variants"]


@pytest.mark.parametrize("case", SAMPLES["choices"], ids=lambda case: json.dumps(case["choices"]))
def test_choices(case: dict[str, Any]) -> None:
    rules = load_rules()
    if case["error"] is None:
        assert parse_choices(case["choices"], rules).keep == frozenset(case["choices"]["keep"])
        return
    with pytest.raises(RedactionError) as raised:
        parse_choices(case["choices"], rules)
    assert raised.value.code == case["error"]

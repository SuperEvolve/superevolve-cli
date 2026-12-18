"""The rule file (rules.json, beside this module), read and checked once into frozen shapes.

The same file is the JS side's (`js/rules.ts`): every pattern is RE2 syntax, run here by google-re2 and
there by re2js, so a rule means the same thing on both sides and runs in linear time on any input.
"""

from __future__ import annotations

import functools
import json
from dataclasses import dataclass
from importlib import resources
from typing import Any

import re2

from .errors import RedactionError

TARGETS = ("text", "json_key")
REPLACEMENTS = ("placeholder", "home")
VALIDATORS = ("luhn", "cn_id_checksum")


@dataclass(frozen=True)
class Category:
    id: str
    label: str
    default: bool
    switchable: bool
    keepable: bool


@dataclass(frozen=True)
class Block:
    """How a match that runs to the end of a plain-text line goes on over the lines after it."""

    line: Any
    end: Any


@dataclass(frozen=True)
class Rule:
    id: str
    category: str
    kind: str
    target: str
    regex: Any
    group: int
    keywords: tuple[str, ...]
    replace: str
    validate: str | None
    skip: Any | None
    value: Any | None
    block: Block | None


@dataclass(frozen=True)
class Placeholder:
    prefix: str
    separator: str
    suffix: str

    def format(self, kind: str, number: int) -> str:
        return f"{self.prefix}{kind}{self.separator}{number}{self.suffix}"

    def pattern(self) -> str:
        """An RE2 pattern for any placeholder, its kind in group 1 and its number in group 2."""
        return f"{re2.escape(self.prefix)}([a-z0-9-]+){re2.escape(self.separator)}([0-9]+){re2.escape(self.suffix)}"


@dataclass(frozen=True)
class WordSettings:
    category: str
    kind: str
    min_length: int
    env_min_length: int
    encoded_min_length: int
    # Names of .env variables whose value is a word however short it is (DB_PASSWORD=pa55wd).
    env_secret_names: Any


@dataclass(frozen=True)
class RuleSet:
    version: int
    placeholder: Placeholder
    words: WordSettings
    categories: tuple[Category, ...]
    rules: tuple[Rule, ...]

    def category(self, category_id: str) -> Category:
        return next(category for category in self.categories if category.id == category_id)


def compile_pattern(pattern: str, where: str) -> Any:
    options = re2.Options()
    options.log_errors = False
    try:
        return re2.compile(pattern, options)
    except re2.error as error:
        raise RedactionError("redaction_rules_invalid", f"{where}: the pattern does not compile ({error})") from error


def _fields(value: Any, names: tuple[str, ...], where: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != set(names):
        raise RedactionError("redaction_rules_invalid", f"{where}: wants exactly the fields {', '.join(names)}")
    return value


def _typed(value: Any, kind: type | tuple[type, ...], where: str) -> Any:
    # bool is an int in Python; a number field never takes true or false.
    if not isinstance(value, kind) or (kind is int and isinstance(value, bool)):
        raise RedactionError("redaction_rules_invalid", f"{where}: wrong type")
    return value


def _one_of(value: Any, allowed: tuple[str | None, ...], where: str) -> Any:
    if value not in allowed:
        raise RedactionError("redaction_rules_invalid", f"{where}: {value!r} is not one of {allowed}")
    return value


def _optional_pattern(value: Any, where: str) -> Any | None:
    return None if value is None else compile_pattern(_typed(value, str, where), where)


def _rule(raw: Any, categories: set[str], index: int) -> Rule:
    where = f"rules[{index}]"
    fields = _fields(raw, ("id", "category", "kind", "target", "regex", "group", "keywords", "replace", "validate", "skip", "value", "block"), where)
    where = f"rule {_typed(fields['id'], str, where)}"
    keywords = tuple(_typed(keyword, str, f"{where} keywords") for keyword in _typed(fields["keywords"], list, f"{where} keywords"))
    # ASCII only: the two sides fold ASCII letters alike, and no other letter into an ASCII one.
    if any(not keyword or not keyword.isascii() or keyword != keyword.lower() for keyword in keywords):
        raise RedactionError("redaction_rules_invalid", f"{where}: a keyword is empty, not ASCII or not lowercase")
    block = None
    if fields["block"] is not None:
        block_fields = _fields(fields["block"], ("line", "end"), f"{where} block")
        block = Block(line=compile_pattern(_typed(block_fields["line"], str, where), where), end=compile_pattern(_typed(block_fields["end"], str, where), where))
    regex = compile_pattern(_typed(fields["regex"], str, where), where)
    group = _typed(fields["group"], int, f"{where} group")
    if not 0 <= group <= regex.groups:
        raise RedactionError("redaction_rules_invalid", f"{where}: group {group} is not a group of the pattern")
    # A json_key rule matches the key and checks the value with `value`; only a text rule runs over lines.
    if fields["target"] == "json_key" and (fields["value"] is None or block is not None):
        raise RedactionError("redaction_rules_invalid", f"{where}: a json_key rule needs a value pattern and has no block")
    if fields["target"] == "text" and fields["value"] is not None:
        raise RedactionError("redaction_rules_invalid", f"{where}: a text rule has no value pattern")
    return Rule(
        id=fields["id"], category=_one_of(fields["category"], tuple(categories), f"{where} category"), kind=_typed(fields["kind"], str, where),
        target=_one_of(fields["target"], TARGETS, f"{where} target"), regex=regex, group=group, keywords=keywords,
        replace=_one_of(fields["replace"], REPLACEMENTS, f"{where} replace"), validate=_one_of(fields["validate"], (None, *VALIDATORS), f"{where} validate"),
        skip=_optional_pattern(fields["skip"], f"{where} skip"), value=_optional_pattern(fields["value"], f"{where} value"), block=block,
    )


def parse_rules(text: str) -> RuleSet:
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as error:
        raise RedactionError("redaction_rules_invalid", f"the rule file is not JSON ({error})") from error
    top = _fields(raw, ("version", "placeholder", "words", "categories", "rules"), "the rule file")
    placeholder = Placeholder(**{name: _typed(value, str, "placeholder") for name, value in _fields(top["placeholder"], ("prefix", "separator", "suffix"), "placeholder").items()})
    words_raw = _fields(top["words"], ("category", "kind", "min_length", "env_min_length", "encoded_min_length", "env_secret_names"), "words")
    words = WordSettings(
        category=_typed(words_raw["category"], str, "words"), kind=_typed(words_raw["kind"], str, "words"),
        **{name: _typed(words_raw[name], int, f"words {name}") for name in ("min_length", "env_min_length", "encoded_min_length")},
        env_secret_names=compile_pattern(_typed(words_raw["env_secret_names"], str, "words env_secret_names"), "words env_secret_names"),
    )
    categories = tuple(
        Category(**{
            name: _typed(value, str if name in ("id", "label") else bool, f"categories[{index}] {name}")
            for name, value in _fields(item, ("id", "label", "default", "switchable", "keepable"), f"categories[{index}]").items()
        })
        for index, item in enumerate(_typed(top["categories"], list, "categories"))
    )
    category_ids = {category.id for category in categories}
    if words.category not in category_ids:
        raise RedactionError("redaction_rules_invalid", f"words: category {words.category!r} is not in categories")
    rules = tuple(_rule(item, category_ids, index) for index, item in enumerate(_typed(top["rules"], list, "rules")))
    if len({rule.id for rule in rules}) != len(rules):
        raise RedactionError("redaction_rules_invalid", "two rules have the same id")
    return RuleSet(version=_typed(top["version"], int, "version"), placeholder=placeholder, words=words, categories=categories, rules=rules)


@functools.cache
def load_rules() -> RuleSet:
    """The rule file shipped with this package."""
    return parse_rules(resources.files(__package__).joinpath("rules.json").read_text(encoding="utf-8"))

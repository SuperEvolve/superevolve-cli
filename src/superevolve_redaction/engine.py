"""The redactor: one file's lines in order, each redacted by the rule file's rules (js/engine.ts does the same).

A line made only of JSON tokens (a JSONL record, or a line of pretty-printed JSON) is redacted string
by string: each string is decoded, redacted, and written back as JSON only when a rule changed it,
so the line stays valid JSON and `\\n` or `\\u...` escapes never hide a value. A string that is itself
a JSON document (a tool call's arguments) is redacted the same way, string by string. A number that a
rule matches (a phone number written as a number) becomes a JSON string. Any other line is redacted
as it is, then each JSON string in it that holds an escape once more decoded; a private key that runs
past the end of such a line is removed from the lines after it.

The rules run in the file's order, each over the text the ones before it left. A value is replaced
by `[已脱敏:<kind>#<n>]`, the same value by the same number throughout the file; a rule with
`replace: "home"` (a user's home directory in a path) by `~`. A value that overlaps a placeholder
already there is left alone, so a second pass never redacts the first pass's placeholders.
"""

from __future__ import annotations

import bisect
import json
import re
import zlib
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

import re2

from .choices import Choices
from .errors import RedactionError
from .rules import Block, Rule, RuleSet, compile_pattern
from .words import variants

# Between JSON tokens: whitespace, and a byte order mark. A string is read by the JSON decoder's own
# scanner (C, any length), which also allows a control character in it as js/engine.ts does; the
# other tokens by these patterns. NaN and Infinity are what Python's json.dumps writes for them.
_SPACE = re.compile("[ \t\r\n\ufeff]*")
_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")
_LITERAL = re.compile(r"true|false|null|NaN|-?Infinity")
# What lies between a key and its value outside JSON: `"key": "value"`.
_COLON = re.compile("[ \t]*:[ \t]*")
_scan_string = json.decoder.scanstring
# A JSON string's body as the decoder reads it, up to its closing quote or an escape JSON does not have.
_STRING_BODY = re.compile(r'[^"\\]*(?:\\(?:["\\/bfnrt]|u[0-9a-fA-F]{4})[^"\\]*)*')
# Tokens a value ends with and starts with: two values with nothing between them are not JSON
# (`138 1234 5678` is not three numbers).
_VALUE_ENDS = frozenset({"string", "number", "literal", "}", "]"})
_VALUE_STARTS = frozenset({"string", "number", "literal", "{", "["})
# What Python's JSON decoder leaves of a \ud800-style escape that has no other half.
_LONE_SURROGATE = re.compile("[\ud800-\udfff]")


@dataclass(frozen=True)
class _Token:
    start: int
    end: int
    kind: str  # "string", "number", "literal", or the character: "{", "}", "[", "]", "," or ":"
    # A string's decoded value (a lone surrogate made U+FFFD), a number as written, else "".
    text: str


@dataclass(frozen=True)
class Existing:
    """Placeholders a file already holds (an earlier pass's): the highest number of each kind, and how many."""

    numbers: dict[str, int]
    counts: dict[str, int]


def existing_placeholders(lines: Iterable[str], rules: RuleSet) -> Existing:
    pattern = compile_pattern(rules.placeholder.pattern(), "placeholder")
    numbers: dict[str, int] = {}
    counts: Counter[str] = Counter()
    for line in lines:
        for match in pattern.finditer(line):
            kind, number = match.group(1), int(match.group(2))
            numbers[kind] = max(numbers.get(kind, 0), number)
            counts[kind] += 1
    return Existing(numbers=numbers, counts=dict(counts))


def _decode_string(text: str, start: int) -> tuple[str, int] | int | None:
    """The JSON string starting at `start` (its quote): its value and where it ends; else where an escape
    JSON does not have stops it, or None when it runs to the end of the text unclosed."""
    try:
        value, end = _scan_string(text, start + 1, False)
    except json.JSONDecodeError:
        stop = _STRING_BODY.match(text, start + 1).end()
        return None if stop == len(text) else stop
    return _LONE_SURROGATE.sub("\ufffd", value), end


def _json_tokens(text: str) -> list[_Token] | None:
    """The text's JSON tokens, or None when anything else is in it."""
    tokens: list[_Token] = []
    position = _SPACE.match(text).end()
    while position < len(text):
        char = text[position]
        if char == '"':
            decoded = _decode_string(text, position)
            if not isinstance(decoded, tuple):
                return None
            token = _Token(position, decoded[1], "string", decoded[0])
        elif char in "{}[],:":
            token = _Token(position, position + 1, char, "")
        elif (number := _NUMBER.match(text, position)) is not None:
            token = _Token(position, number.end(), "number", number.group())
        elif (literal := _LITERAL.match(text, position)) is not None:
            token = _Token(position, literal.end(), "literal", "")
        else:
            return None
        if tokens and token.kind in _VALUE_STARTS and tokens[-1].kind in _VALUE_ENDS:
            return None
        tokens.append(token)
        position = _SPACE.match(text, token.end).end()
    return tokens


def _nested_tokens(value: str) -> list[_Token] | None:
    """A decoded string's own JSON tokens when it is a JSON object or array."""
    if not value.lstrip(" \t\r\n\ufeff").startswith(("{", "[")):
        return None
    return _json_tokens(value)


def _luhn(value: str) -> bool:
    digits = [int(char) for char in value]
    total = sum(digits[-1::-2]) + sum(sum(divmod(2 * digit, 10)) for digit in digits[-2::-2])
    return total % 10 == 0


_ID_WEIGHTS = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)


def _cn_id_checksum(value: str) -> bool:
    """GB 11643-1999: the 18th character is ISO 7064 MOD 11-2 of the first 17."""
    return "10X98765432"[sum(int(char) * weight for char, weight in zip(value[:17], _ID_WEIGHTS, strict=True)) % 11] == value[17].upper()


_VALIDATE = {"luhn": _luhn, "cn_id_checksum": _cn_id_checksum}


@dataclass
class Redactor:
    """Redacts one file: create one per file, feed it the file's lines in order with `redact_line`."""

    rules: RuleSet
    choices: Choices
    words: tuple[str, ...]
    numbering: dict[str, int]
    found: Counter[str] = field(default_factory=Counter)
    kept: Counter[str] = field(default_factory=Counter)
    lines: int = 0

    def __post_init__(self) -> None:
        enabled = {category.id for category in self.rules.categories if self.choices.categories.get(category.id, category.default)}
        self._enabled = enabled
        self._keepable = {category.id for category in self.rules.categories if category.keepable}
        active = [rule for rule in self.rules.rules if rule.category in enabled]
        # The member's words last: a word inside a token, an address or a password would otherwise leave
        # the rest of it to rules that skip what overlaps a placeholder.
        self._text_rules = tuple([rule for rule in active if rule.target == "text"] + ([self._words_rule()] if self.words else []))
        self._field_rules = tuple(rule for rule in active if rule.target == "json_key")
        self._protected = compile_pattern(self.rules.placeholder.pattern(), "placeholder")
        self._numbers: dict[str, dict[str, int]] = {}
        self._next = dict(self.numbering)
        self._block: Block | None = None
        self._repeating = False

    def _words_rule(self) -> Rule:
        settings = self.rules.words
        shapes = sorted({shape for word in self.words for shape in variants(word, settings)}, key=lambda shape: (-len(shape), shape))
        return Rule(
            id=settings.kind, category=settings.category, kind=settings.kind, target="text", regex=compile_pattern("|".join(map(_caseless, shapes)), "words"),
            group=0, keywords=tuple(sorted({_ascii_lower(shape) for shape in shapes})), replace="placeholder", validate=None, skip=None, value=None, block=None,
        )

    def enabled(self, category: str) -> bool:
        return category in self._enabled

    def next_numbers(self) -> dict[str, int]:
        """The highest number of each kind so far: the `numbering` of a later pass over what this one wrote."""
        return dict(self._next)

    def redact_line(self, line: str) -> str:
        """One line of the file, without its line ending."""
        self.lines += 1
        if self._block is not None:
            block, self._block = self._block, None
            end = block.end.search(line)
            if end is not None:
                line = line[end.end():]
            elif block.line.search(line) is not None:
                self._block = block
                return ""
        tokens = _json_tokens(line)
        redacted = self._redact_tokens(line, tokens) if tokens is not None else self._redact_raw(line)
        return line if redacted is None else redacted

    def _redact_raw(self, line: str) -> str | None:
        """A line that is not JSON: the rules over its text, then its JSON strings, again until nothing
        changes (a string written back without its escapes shows the rules what they could not see
        before), or None when nothing changed."""
        return self._settled(self._redact_raw_once, line)

    def _settled(self, step: Callable[[str], str | None], text: str) -> str | None:
        """`step` applied until it changes nothing, or None when the first changed nothing. A kept value
        is counted on the first application only: the later ones see it again."""
        result = step(text)
        if result is None:
            return None
        repeating, self._repeating = self._repeating, True
        while (again := step(result)) is not None:
            result = again
        self._repeating = repeating
        return result

    def _redact_raw_once(self, text: str) -> str | None:
        raw = self._redact(text, raw=True)
        strings = self._redact_strings(text if raw is None else raw)
        return raw if strings is None else strings

    def _redact_tokens(self, text: str, tokens: list[_Token]) -> str | None:
        """The text with each string and number redacted, or None when none changed."""
        pieces: list[str] = []
        last = 0
        for index, token in enumerate(tokens):
            if token.kind not in ("string", "number"):
                continue
            key = _key_before(tokens, index)
            redacted = self._redact_field(key, token.text) if key is not None else None
            if redacted is None:
                redacted = self._redact_value(token.text) if token.kind == "string" else self._redact(token.text, raw=False)
            if redacted is None:
                continue
            pieces.extend((text[last:token.start], json.dumps(redacted, ensure_ascii=False)))
            last = token.end
        if not pieces:
            return None
        pieces.append(text[last:])
        return "".join(pieces)

    def _redact_value(self, value: str) -> str | None:
        """A decoded string: string by string when it is itself a JSON document, else as text."""
        nested = _nested_tokens(value)
        return self._redact(value, raw=False) if nested is None else self._redact_tokens(value, nested)

    def _redact_strings(self, text: str) -> str | None:
        """A line that is not JSON: each JSON string in it that follows `"key":` through the field rules,
        as in a JSON line, and each that holds an escape decoded and redacted (`\\u0040` or `\\n` hide
        nothing there either), or None when none changed."""
        pieces: list[str] = []
        last = position = 0
        before: tuple[str, int] | None = None
        while (start := text.find('"', position)) != -1:
            decoded = _decode_string(text, start)
            if decoded is None:
                break  # unclosed: a string from any quote after this one runs to the end unclosed too
            if isinstance(decoded, int):
                position = decoded  # no quote before this escape starts a string either
                continue
            value, end = decoded
            position = end
            key = before[0] if before is not None and _COLON.fullmatch(text, before[1], start) is not None else None
            before = (value, end)
            redacted = self._redact_field(key, value) if key is not None else None
            if redacted is None and "\\" in text[start:end]:
                redacted = self._redact_value(value)
            if redacted is not None:
                pieces.extend((text[last:start], json.dumps(redacted, ensure_ascii=False)))
                last = end
        if not pieces:
            return None
        pieces.append(text[last:])
        return "".join(pieces)

    def _redact_field(self, key: str, value: str) -> str | None:
        for rule in self._field_rules:
            if rule.regex.search(key) is None or rule.value.search(value) is None or self._protected.search(value) is not None:
                continue
            if rule.skip is not None and rule.skip.search(value) is not None:
                continue
            if self._kept(rule, value):
                continue
            self.found[rule.id] += 1
            return self._placeholder(rule, value)
        return None

    def _redact(self, text: str, *, raw: bool) -> str | None:
        """The text with every enabled rule applied, again until none changes it (a home directory
        becoming `~` frees a match that overlapped its placeholder), or None when none changed it.
        It ends: each change turns text that is not a placeholder into one, or into `~`."""
        return self._settled(lambda current: self._redact_once(current, raw=raw), text)

    def _redact_once(self, text: str, *, raw: bool) -> str | None:
        data = text.encode("utf-8")
        lower = _ascii_lower(text)
        homes: list[str] = []
        changed = False
        for rule in self._text_rules:
            if rule.keywords and not any(keyword in lower for keyword in rule.keywords):
                continue
            applied = self._apply(rule, data, raw, homes)
            if applied is not None:
                data, changed = applied, True
                lower = data.lower().decode("utf-8")
        if not changed:
            return None
        result = data.decode("utf-8")
        for placeholder in homes:
            result = result.replace(placeholder, "~")
        return result

    def _apply(self, rule: Rule, data: bytes, raw: bool, homes: list[str]) -> bytes | None:
        """One rule over UTF-8 bytes (google-re2 then reads them once, not once a match)."""
        pieces: list[bytes] = []
        last = position = 0
        protected: list[tuple[int, int]] | None = None
        begins: list[int] = []
        while (match := rule.regex.search(data, position)) is not None:
            start, end = match.span(rule.group)
            if end <= start:
                raise RedactionError("redaction_rules_invalid", f"rule {rule.id} matched an empty value")
            # Go on after the value, not the match: a boundary character a match took after its value
            # (`[^0-9]` after a phone number) may be the boundary before the next value.
            position = end
            if protected is None:
                protected = [placeholder.span() for placeholder in self._protected.finditer(data)]
                begins = [begin for begin, _ in protected]
            if _overlaps(protected, begins, start, end):
                continue
            value = data[start:end].decode("utf-8")
            if not self._wanted(rule, value) or self._kept(rule, value):
                continue
            placeholder = self._placeholder(rule, value)
            if rule.replace == "home":
                homes.append(placeholder)
            pieces.extend((data[last:start], placeholder.encode("utf-8")))
            last = end
            self.found[rule.id] += 1
            if raw and rule.block is not None and match.end() == len(data):
                self._block = rule.block
        if not pieces:
            return None
        pieces.append(data[last:])
        return b"".join(pieces)

    @staticmethod
    def _wanted(rule: Rule, value: str) -> bool:
        if rule.skip is not None and rule.skip.search(value) is not None:
            return False
        return rule.validate is None or _VALIDATE[rule.validate](value)

    def _kept(self, rule: Rule, value: str) -> bool:
        if rule.category in self._keepable and value in self.choices.keep:
            if not self._repeating:
                self.kept[rule.id] += 1
            return True
        return False

    def _placeholder(self, rule: Rule, value: str) -> str:
        numbers = self._numbers.setdefault(rule.kind, {})
        # A value of a category that cannot be kept (an image) is known by its size and CRC-32, not held.
        key = value if rule.category in self._keepable else _digest(value)
        if key not in numbers:
            numbers[key] = self._next.get(rule.kind, 0) + 1
            self._next[rule.kind] = numbers[key]
        return self.rules.placeholder.format(rule.kind, numbers[key])

    def summary(self) -> dict[str, object]:
        """What this pass removed and kept, by category and by rule (counts only, never a value)."""
        categories = {
            category.id: {
                "enabled": category.id in self._enabled,
                "found": sum(count for rule_id, count in self.found.items() if self._category_of(rule_id) == category.id),
                "kept": sum(count for rule_id, count in self.kept.items() if self._category_of(rule_id) == category.id),
            }
            for category in self.rules.categories
        }
        return {"rules_version": self.rules.version, "categories": categories, "rules": dict(sorted(self.found.items())), "words": len(self.words)}

    def redact_text(self, text: str) -> str:
        """Text that is not a line of the file (its name), redacted as a line is, numbered with the file."""
        redacted = self._redact(text, raw=False)
        return text if redacted is None else redacted

    def _category_of(self, rule_id: str) -> str:
        if rule_id == self.rules.words.kind and self.words:
            return self.rules.words.category
        return next(rule.category for rule in self.rules.rules if rule.id == rule_id)


def _ascii_lower(text: str) -> str:
    """Only A-Z lowered: Python's and JavaScript's Unicode case tables are of different versions."""
    return text.encode("utf-8").lower().decode("utf-8")


def _caseless(word: str) -> str:
    """The word as an RE2 pattern matching it in any case of its ASCII letters, and only of those."""
    return "".join(f"[{char.lower()}{char.upper()}]" if char.isascii() and char.isalpha() else re2.escape(char) for char in word)


def _overlaps(spans: list[tuple[int, int]], begins: list[int], start: int, end: int) -> bool:
    """Whether [start, end) overlaps one of `spans` (in order, apart from each other; `begins` their starts)."""
    index = bisect.bisect_left(begins, end) - 1
    return index >= 0 and spans[index][1] > start


def _key_before(tokens: list[_Token], index: int) -> str | None:
    """The key whose value the token at `index` is, when it follows `"key":`."""
    if index < 2 or tokens[index - 1].kind != ":" or tokens[index - 2].kind != "string":
        return None
    return tokens[index - 2].text


def _digest(value: str) -> str:
    data = value.encode("utf-8")
    return f"{len(data)}:{zlib.crc32(data)}"

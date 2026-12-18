"""The words a member asks to remove, and the shapes each is looked for in.

A word is matched in any case of its ASCII letters, as it is, percent-encoded (as in a URL, also with
`+` for a space), JSON-escaped (`\\u5f20`, as Python's json.dumps writes what is not ASCII), with
no-break spaces, and in base64 and base64url at each of the three byte
alignments, so `user:password` in a Basic header still loses its password. A base64 shape shorter
than the rule file's `words.encoded_min_length` is not looked for: that short, it turns up by chance
in other base64.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from urllib.parse import quote

from .errors import RedactionError
from .rules import WordSettings, compile_pattern

# NAME=value or export NAME=value, the way a .env file writes a variable; RE2, as on the JS side.
_ENV_LINE = compile_pattern(r"^(?:export[ \t]+)?([A-Za-z_][A-Za-z0-9_]*)[ \t]*=[ \t]*(.*)$", "a .env line")
# A value in quotes (what follows the closing quote is not the value), else up to a # comment.
_ENV_VALUE = compile_pattern(r"^(?:\"([^\"]*)\"|'([^']*)'|(.*?)(?:[ \t]+#.*)?$)", "a .env value")
_BLANK = " \t\r\f\v"


@dataclass(frozen=True)
class WordList:
    words: tuple[str, ...]
    # Values of .env lines too short to be words alone (PORT=8080, DEBUG=1): their lines are words still.
    short_env_values: int


def words_from_text(text: str, settings: WordSettings) -> WordList:
    """One word a line, as it is. A line of a .env file also gives its value as a word: unquoted,
    without a # comment, when it has at least `words.env_min_length` characters or its name is a
    secret's (`words.env_secret_names`). Blank lines and lines starting with # are skipped. A word
    shorter than `words.min_length` is an error (`redaction_word_too_short`): it would remove too much."""
    words: list[str] = []
    short_env_values = 0
    for line in text.split("\n"):
        stripped = line.strip(_BLANK)
        if not stripped or stripped.startswith("#"):
            continue
        if len(stripped) < settings.min_length:
            raise RedactionError("redaction_word_too_short", f"a word has {len(stripped)} characters; at least {settings.min_length} are needed")
        words.append(stripped)
        env = _ENV_LINE.search(stripped)
        if env is None:
            continue
        value = _env_value(env.group(2))
        secret = settings.env_secret_names.search(env.group(1)) is not None
        if len(value) >= settings.env_min_length or (secret and len(value) >= settings.min_length):
            words.append(value)
        else:
            short_env_values += 1
    return WordList(words=tuple(dict.fromkeys(words)), short_env_values=short_env_values)


def _env_value(raw: str) -> str:
    match = _ENV_VALUE.search(raw)
    return next(group for group in match.groups() if group is not None).strip(_BLANK)


def variants(word: str, settings: WordSettings) -> tuple[str, ...]:
    """The shapes a word is looked for in, first the word itself."""
    encoded = quote(word, safe="")
    # Percent-encoded with + for a space (a form), JSON-escaped, and with no-break spaces (a web page).
    found = [word, encoded, encoded.replace("%20", "+"), json.dumps(word)[1:-1], word.replace(" ", "\u00a0")]
    data = word.encode("utf-8")
    for shift in range(3):
        encoded = base64.b64encode(bytes(shift) + data).decode("ascii")
        # The characters whose six bits all come from the word's own bytes.
        stable = encoded[-(-8 * shift // 6):(8 * (shift + len(data))) // 6]
        if len(stable) >= settings.encoded_min_length:
            found.extend((stable, stable.replace("+", "-").replace("/", "_")))
    return tuple(dict.fromkeys(found))

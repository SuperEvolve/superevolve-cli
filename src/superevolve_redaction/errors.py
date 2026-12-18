"""The one error type of the package, with stable codes (the JS side has the same codes)."""

from __future__ import annotations


class RedactionError(Exception):
    """A redaction that cannot be done; nothing is passed on unredacted. `code` is stable:

    redaction_rules_invalid    the rule file is not the documented shape, a pattern does not compile,
                               or a rule matched an empty value
    trajectory_not_text        the input is not UTF-8 text, or holds a NUL character
    trajectory_zstd_invalid    the input starts as zstd but does not decompress, or ends inside a frame
    redaction_word_too_short   a word the member gave is shorter than the rule file's `words.min_length`
    redaction_choices_invalid  the member's choices are not the documented shape, name a category the
                               rule file does not have, or turn off one that cannot be turned off
    """

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message

"""What the member chose on the preview: which categories to turn on or off, and which values to keep.

The browser sends them with the upload, `{"categories": {"<category>": true|false, ...}, "keep": ["<value>", ...]}`,
so the second pass removes what the first removed and keeps what the member kept. A category may be
turned off only when the rule file marks it `switchable`; a kept value is kept only in a category
the rule file marks `keepable`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .errors import RedactionError
from .rules import RuleSet


@dataclass(frozen=True)
class Choices:
    categories: dict[str, bool]
    keep: frozenset[str]


def parse_choices(raw: Any, rules: RuleSet) -> Choices:
    if not isinstance(raw, dict) or set(raw) != {"categories", "keep"}:
        raise RedactionError("redaction_choices_invalid", 'the choices are {"categories": {...}, "keep": [...]}')
    categories, keep = raw["categories"], raw["keep"]
    if not isinstance(categories, dict) or not all(isinstance(value, bool) for value in categories.values()):
        raise RedactionError("redaction_choices_invalid", "categories maps a category to true or false")
    if not isinstance(keep, list) or not all(isinstance(value, str) and value for value in keep):
        raise RedactionError("redaction_choices_invalid", "keep is a list of the values to keep")
    known = {category.id: category for category in rules.categories}
    for name, on in categories.items():
        if name not in known:
            raise RedactionError("redaction_choices_invalid", f"no category {name!r} in rule file version {rules.version}")
        if not on and not known[name].switchable:
            raise RedactionError("redaction_choices_invalid", f"category {name!r} cannot be turned off")
    return Choices(categories=dict(categories), keep=frozenset(keep))


def default_choices() -> Choices:
    """Every category as the rule file has it, nothing kept: what a file imported without the browser gets."""
    return Choices(categories={}, keep=frozenset())

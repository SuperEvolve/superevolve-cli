"""SuperEvolve's redaction of an agent's trajectory before it is stored: one RE2 rule file
(rules.json) that this package runs with google-re2 and the JS side of the package with re2js."""

from .choices import Choices, default_choices, parse_choices
from .engine import Existing, Redactor, existing_placeholders
from .errors import RedactionError
from .rules import RuleSet, load_rules, parse_rules
from .stream import open_source, read_lines
from .words import WordList, variants, words_from_text

__all__ = [
    "Choices", "Existing", "RedactionError", "Redactor", "RuleSet", "WordList", "default_choices", "existing_placeholders",
    "load_rules", "open_source", "parse_choices", "parse_rules", "read_lines", "variants", "words_from_text",
]

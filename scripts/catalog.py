"""Keeps the Chinese catalog in step with the English text in the source.

    uv run python scripts/catalog.py [--add zh.json ...]   rewrite superevolve.po and superevolve.mo
    uv run python scripts/catalog.py --check               exit 1 when they are out of step

Every `_("…")` and `ngettext("…", "…", n)` in src/superevolve is a message. Its Chinese
comes from the .po already there, or from a JSON file given with --add ({"English": "中文"}; for
`ngettext` the key is the singular). A message with no Chinese, Chinese whose {placeholders} differ
from the English, or a message that is not a plain string literal is an error: nothing is written.
Messages no longer in the source are dropped."""

from __future__ import annotations

import argparse
import ast
import io
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

from babel.messages.catalog import Catalog
from babel.messages.extract import extract_from_dir
from babel.messages.mofile import write_mo
from babel.messages.pofile import read_po, write_po

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "src" / "superevolve"
PO = SOURCE / "locale" / "zh" / "LC_MESSAGES" / "superevolve.po"
MO = PO.with_suffix(".mo")
KEYWORDS = {"_": None, "ngettext": (1, 2)}
STAMP = datetime(2026, 12, 18, tzinfo=UTC)
PLACEHOLDER = re.compile(r"(?<!\{)\{([^{}]*)\}(?!\})")
CHINESE = re.compile(r"[\u3400-\u9fff\uff00-\uffef\u3000-\u303f]")


def literal_problems(source: Path) -> list[str]:
    """Calls of _ or ngettext whose text is not a plain string literal (an f-string, a name):
    the catalog cannot see them, so they would never be translated. A string with Chinese in it: the
    source is English. And an assignment to `_` in a module that translates: it hides the
    translation function in that scope."""
    problems = []
    for path in sorted(source.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        translates = any(isinstance(node, ast.ImportFrom) and node.module and node.module.endswith("i18n") and any(name.name == "_" for name in node.names) for node in ast.walk(tree))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and CHINESE.search(node.value):
                problems.append(f"{path.relative_to(source)}:{node.lineno}: Chinese text belongs in the catalog: write it in English inside _()")
            if translates and isinstance(node, ast.Name) and node.id == "_" and isinstance(node.ctx, ast.Store):
                problems.append(f"{path.relative_to(source)}:{node.lineno}: assigns to _, which hides the translation function")
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in KEYWORDS:
                texts = node.args[:2] if node.func.id == "ngettext" else node.args[:1]
                if len(texts) != (2 if node.func.id == "ngettext" else 1) or not all(isinstance(t, ast.Constant) and isinstance(t.value, str) for t in texts):
                    problems.append(f"{path.relative_to(source)}:{node.lineno}: {node.func.id}() needs plain string literals")
    return problems


def placeholders(text: str) -> set[str]:
    return set(PLACEHOLDER.findall(text))


def build(additions: dict[str, str]) -> tuple[bytes, bytes, list[str]]:
    """The .po and .mo the source calls for, and the problems that keep them from being written."""
    problems = literal_problems(SOURCE)
    known: dict[str, str] = {}
    if PO.exists():
        with PO.open("rb") as file:
            for message in read_po(file):
                if message.id:
                    singular = message.id[0] if isinstance(message.id, tuple) else message.id
                    known[singular] = message.string[0] if isinstance(message.string, tuple) else message.string
    known.update(additions)
    catalog = Catalog(
        locale="zh", domain="superevolve", project="superevolve", version="", creation_date=STAMP, revision_date=STAMP, fuzzy=False,
        header_comment="# The Chinese text of se. scripts/catalog.py writes this file from the source: change msgstr lines only.",
        copyright_holder="SuperEvolve", msgid_bugs_address="https://github.com/SuperEvolve/superevolve-cli/issues",
        last_translator="SuperEvolve", language_team="SuperEvolve",
    )
    for path, line, message, _comments, _context in extract_from_dir(str(SOURCE), method_map=[("**.py", "python")], keywords=KEYWORDS):
        english = message if isinstance(message, tuple) else (message,)
        chinese = known.get(english[0], "")
        if not chinese:
            problems.append(f"{path}:{line}: no Chinese for {english[0]!r}")
        elif any(placeholders(text) != placeholders(chinese) for text in english):
            problems.append(f"{path}:{line}: placeholders differ between {english[0]!r} and {chinese!r}")
        catalog.add(message, (chinese,) if isinstance(message, tuple) else chinese, locations=[(path, None)])
    po, mo = io.BytesIO(), io.BytesIO()
    write_po(po, catalog, width=0, sort_output=True, include_lineno=False, ignore_obsolete=True)
    write_mo(mo, catalog)
    return po.getvalue(), mo.getvalue(), sorted(set(problems))


def main() -> int:
    parser = argparse.ArgumentParser(description="Keep the Chinese catalog in step with the source.")
    parser.add_argument("--check", action="store_true", help="exit 1 when the catalog is out of step; write nothing")
    parser.add_argument("--add", type=Path, action="append", default=[], metavar="JSON", help='Chinese for new messages: {"English": "中文"}')
    parser.add_argument("--files", nargs="+", metavar="PATH", help="only report the problems of these source files (relative to src/superevolve, e.g. commands/runs.py); write nothing")
    args = parser.parse_args()
    additions: dict[str, str] = {}
    for path in args.add:
        additions.update(json.loads(path.read_text(encoding="utf-8")))
    po, mo, problems = build(additions)
    if args.files:
        problems = [problem for problem in problems if problem.split(":", 1)[0] in args.files]
        print("\n".join(problems) or "no problems in " + ", ".join(args.files), file=sys.stderr)
        return 1 if problems else 0
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    current = (PO.read_bytes() if PO.exists() else b"", MO.read_bytes() if MO.exists() else b"")
    if args.check:
        if current != (po, mo):
            print("the catalog is out of step with the source: run uv run python scripts/catalog.py", file=sys.stderr)
            return 1
        return 0
    PO.parent.mkdir(parents=True, exist_ok=True)
    PO.write_bytes(po)
    MO.write_bytes(mo)
    return 0


if __name__ == "__main__":
    sys.exit(main())

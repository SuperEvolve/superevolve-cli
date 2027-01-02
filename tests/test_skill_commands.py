"""Every se command and flag a skill tells an agent to run is one this se has: they ship together."""
import argparse
import re
from pathlib import Path

import pytest

from superevolve.cli import build_parser

ROOT = Path(__file__).resolve().parents[1]
COMMAND = re.compile(r"(?<![\w/.-])se((?: [a-z][a-z-]*)+)((?: [^`\n]*)?)")


def subcommands(parser: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser] | None:
    return next((dict(action.choices) for action in parser._actions if isinstance(action, argparse._SubParsersAction)), None)


def unknown(text: str) -> set[str]:
    found = set()
    for match in COMMAND.finditer(text):
        parser, path = build_parser(), ["se"]
        for word in match[1].split():
            choices = subcommands(parser)
            if choices is None:
                break
            path.append(word)
            if word not in choices:
                found.add(" ".join(path))
                break
            parser = choices[word]
        else:
            if subcommands(parser) is None:
                flags = {flag for action in parser._actions for flag in action.option_strings}
                found |= {" ".join([*path, flag]) for flag in re.findall(r"(?<!\S)(--[a-z][a-z-]*)", match[2].split("`")[0]) if flag not in flags}
    return found


def test_what_is_not_a_command_is_found():
    assert unknown("run `se bench --jsonl`, `se skill install` or `se benchmark list --nothing`") == {"se bench", "se skill install", "se benchmark list --nothing"}


PAGES = sorted(path.relative_to(ROOT / "skills").as_posix() for path in ROOT.glob("skills/**/*.md"))
MOVED = re.compile(r"se (?:eval (?:table|score)|benchmark (?:review|criteria))\b")


@pytest.mark.parametrize("page", PAGES)
def test_the_commands_of_a_skill_exist(page):
    text = (ROOT / "skills" / page).read_text(encoding="utf-8")
    assert unknown(text) == set() and not MOVED.search(text)


@pytest.mark.parametrize("page", PAGES)
def test_a_skill_is_read_whole_and_its_links_lead_somewhere(page):
    path = ROOT / "skills" / page
    text = path.read_text(encoding="utf-8")
    assert len(text.encode()) < 16_000  # An agent's tool cuts what is much longer, and then it guesses.
    for link, anchor in re.findall(r"\]\((?!https?:)([^)#]*)(#[^)]*)?\)", text):
        target = path.parent / link if link else path
        assert target.exists(), link
        heads = {re.sub(r"[^\w\- ]", "", head.strip().lower()).replace(" ", "-") for head in re.findall(r"^#+ (.*)$", target.read_text(encoding="utf-8"), re.MULTILINE)}
        assert not anchor or anchor[1:] in heads, (link, anchor)

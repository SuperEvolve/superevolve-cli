"""A skill of this computer as what an agent in the cloud is set up with: its folder, and instructions to use it."""

from __future__ import annotations

import re
import shutil
from collections.abc import Mapping
from pathlib import Path

from .comparison_local import LAUNCHERS, skill_of
from .comparison_ratings import write
from .comparison_tasks import _load
from .comparison_work import known
from .errors import invalid_input
from .i18n import _

TOLD = "Use the {name} skill for every task: read its SKILL.md before anything else and follow it.\n"
FILES = {"claude": {"CLAUDE.md": TOLD}, "codex": {"AGENTS.md": TOLD}, "opencode": {"AGENTS.md": TOLD, "opencode.json": "{{}}\n"},
         "dsh": {"manifest.yaml": "name: skill\ndsh_bundles: []\n", "prompts/main.md": TOLD}}


def package(harness: str, given: str, into: Path, *, cwd: Path, home: Path, environ: Mapping[str, str]) -> str:
    """Write the directory of an agent with this skill, and return what to show of the skill."""
    launcher = LAUNCHERS[{"claude": "claude-code", "opencode": "opencode"}.get(harness, "codex")]
    name, shown, folder = skill_of(launcher, given, cwd, home, environ, whole=True)
    if folder is None:
        raise invalid_input(_("No such skill on this computer: {name}. Give its name, or the directory of its SKILL.md.").format(name=given))
    shutil.copytree(folder, into / "skills" / name, ignore=shutil.ignore_patterns(".*", "__pycache__", "node_modules"))
    for path, text in FILES[harness].items():
        place = into / path
        place.parent.mkdir(parents=True, exist_ok=True)
        place.write_text(text.format(name=name), encoding="utf-8")
    return shown


def _record(root: Path, candidate: str) -> Path:
    return root / "sent" / (candidate + ".json")


def remember(root: Path, candidate: str, shown: str) -> None:
    write(_record(root, candidate), {"skill": shown})


def sent(root: Path, candidate: object) -> str | None:
    """What this computer sent as a candidate, by the id the service gave it."""
    if not isinstance(candidate, str) or not re.fullmatch(r"[\w.-]+", candidate):
        return None
    shown = (_load(_record(root, candidate)) or known(root, "skills", candidate)).get("skill")
    return shown if isinstance(shown, str) else None

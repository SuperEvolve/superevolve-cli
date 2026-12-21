"""The agents installed on this computer and the skills each one reads, as `se agent connect` reports
them: for every skill only its name and description (the SKILL.md frontmatter), never its body or files.

Where each agent is told installed and where it reads skills from, by its own documentation (checked
2026-12-21):

- Claude Code: `~/.claude` or `claude` on PATH. Skills in `~/.claude/skills`, and `.claude/skills`
  of a project (code.claude.com/docs/en/skills).
- Codex: `$CODEX_HOME` (default `~/.codex`) or `codex` on PATH. Skills in `~/.agents/skills`, and
  `.agents/skills` of a project (developers.openai.com/codex/skills).
- Cursor: `~/.cursor`, `cursor` on PATH or Cursor.app. Skills in `~/.cursor/skills` and
  `~/.agents/skills`, and for compatibility `~/.claude/skills` and `~/.codex/skills`; the same four
  in a project (cursor.com/docs/skills).
- Antigravity: `~/.gemini/antigravity`, `agy` or `antigravity` on PATH, or Antigravity.app. Skills in
  `~/.gemini/config/skills`, `~/.agents/skills` and the older `~/.gemini/antigravity/skills`, and
  `.agents/skills` (or the older `.agent/skills`) of a project (antigravity.google/docs/skills).
- Trae: `~/.trae` (TRAE) or `~/.trae-cn` (TRAE CN), or their app. Skills in `~/.trae/skills` or
  `~/.trae-cn/skills`, and `.trae/skills` and `.agents/skills` of a project (docs.trae.ai/ide/skills,
  docs.trae.cn/ide/skills).

WorkBuddy is not looked for: its documentation names no directory it reads skills from.

A skill is a directory holding SKILL.md; a directory without one is looked into once more (Claude
Code keeps the skills of a claude.ai account in `skills/synced/`, Antigravity versioned skills in
`<skill>/<version>/`). The SuperEvolve skills `se skill install` put into a directory (its
`.superevolve-skills.json` names them) are not the person's own and are left out.
"""

from __future__ import annotations

import json
import platform
import re
import shutil
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# The longest a skill's name and description are sent; the service refuses longer ones. The Agent
# Skills specification allows 64 and 1024.
NAME_LIMIT = 128
DESCRIPTION_LIMIT = 1024
# The most skills sent per agent, as the service takes them.
SKILL_LIMIT = 500
# What of a SKILL.md is read: its frontmatter is at its top.
READ_LIMIT = 64 * 1024
RECORD = ".superevolve-skills.json"
APPLICATIONS = Path("/Applications")
WHICH: Callable[[str], str | None] = shutil.which


@dataclass(frozen=True)
class Agent:
    kind: str
    label: str
    # In the home directory, any of these marks the agent installed; so does any of `commands` on
    # PATH and any of `apps` in /Applications.
    homes: tuple[str, ...]
    commands: tuple[str, ...]
    apps: tuple[str, ...]
    # Where it reads skills from, in the home directory and in a project, most specific first.
    user_dirs: tuple[str, ...]
    project_dirs: tuple[str, ...]


AGENTS: tuple[Agent, ...] = (
    Agent("claude-code", "Claude Code", (".claude",), ("claude",), (), (".claude/skills",), (".claude/skills",)),
    Agent("codex", "Codex", (".codex",), ("codex",), (), (".agents/skills",), (".agents/skills",)),
    Agent("cursor", "Cursor", (".cursor",), ("cursor",), ("Cursor.app",),
          (".cursor/skills", ".agents/skills", ".claude/skills", ".codex/skills"), (".cursor/skills", ".agents/skills", ".claude/skills", ".codex/skills")),
    Agent("antigravity", "Antigravity", (".gemini/antigravity",), ("agy", "antigravity"), ("Antigravity.app",),
          (".gemini/config/skills", ".agents/skills", ".gemini/antigravity/skills"), (".agents/skills", ".agent/skills")),
    Agent("trae", "Trae", (".trae", ".trae-cn"), (), ("Trae.app", "Trae CN.app"), (".trae/skills", ".trae-cn/skills"), (".trae/skills", ".agents/skills")),
)
LABELS = {agent.kind: agent.label for agent in AGENTS}


def installed(home: Path, environ: Mapping[str, str], which: Callable[[str], str | None] | None = None,
              applications: Path | None = None) -> list[Agent]:
    """The agents this computer has, in AGENTS' order. `which` finds a program on PATH and
    `applications` is where apps are installed (tests give their own)."""
    which = which or WHICH
    applications = applications or APPLICATIONS
    found = []
    for agent in AGENTS:
        homes = [home / name for name in agent.homes]
        if agent.kind == "codex" and environ.get("CODEX_HOME"):
            homes.append(Path(environ["CODEX_HOME"]))
        if (any(path.is_dir() for path in homes) or any(which(command) for command in agent.commands)
                or any((applications / app).is_dir() for app in agent.apps)):
            found.append(agent)
    return found


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] == '"':
        try:
            return str(json.loads(value))
        except ValueError:
            return value[1:-1]
    if len(value) >= 2 and value[0] == value[-1] == "'":
        return value[1:-1].replace("''", "'")
    return value


def frontmatter(text: str) -> dict[str, str]:
    """The top-level string fields of a SKILL.md's YAML frontmatter: plain, quoted, and block scalars
    (`|`, `>` and their `-`/`+` forms), and a plain value continued on indented lines. Nothing else of
    YAML is needed for a name and a description, and nothing of the file below the frontmatter is read."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() in ("---", "..."))
    except StopIteration:
        return {}
    fields: dict[str, str] = {}
    body = lines[1:end]
    i = 0
    while i < len(body):
        match = re.match(r"^([A-Za-z_][\w-]*)\s*:(?:\s+(.*))?$", body[i])
        i += 1
        if not match:
            continue
        key, value = match[1], (match[2] or "").strip()
        if value and value[0] not in "|>" and " #" in value and value[0] not in "'\"":
            value = value.split(" #", 1)[0].rstrip()
        continued = []
        while i < len(body) and (not body[i].strip() or body[i][:1] in (" ", "\t")):
            continued.append(body[i])
            i += 1
        if value[:1] in ("|", ">"):
            kept = [line.strip() for line in continued]
            while kept and not kept[-1]:
                kept.pop()
            if value[0] == "|":
                fields[key] = "\n".join(kept)
            else:
                paragraphs = " ".join(line if line else "\n" for line in kept)
                fields[key] = re.sub(r" ?\n ?", "\n", paragraphs).strip()
        elif value:
            fields[key] = _unquote(" ".join([value, *(line.strip() for line in continued if line.strip())]))
        elif continued:
            fields[key] = " ".join(line.strip() for line in continued if line.strip())
    return fields


def read_skill(folder: Path) -> dict[str, str] | None:
    """A skill's name and description, from the frontmatter of its SKILL.md; its directory's name
    when the frontmatter names none. None when the folder holds no SKILL.md that can be read."""
    try:
        with (folder / "SKILL.md").open("rb") as file:
            head = file.read(READ_LIMIT).decode("utf-8", errors="replace")
    except OSError:
        return None
    fields = frontmatter(head)
    name = " ".join((fields.get("name") or folder.name).split())[:NAME_LIMIT]
    description = fields.get("description", "").strip()[:DESCRIPTION_LIMIT]
    return {"name": name or folder.name[:NAME_LIMIT], "description": description}


def _superevolve_skills(directory: Path) -> set[str]:
    """The skills `se skill install` put into a directory, by its install record."""
    try:
        record = json.loads((directory / RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    names = record.get("skills") if isinstance(record, dict) else None
    return {name for name in names if isinstance(name, str)} if isinstance(names, list) else set()


def _folders(directory: Path) -> Iterable[Path]:
    """The skill directories in a skills directory, by name, and one level further in a directory
    that is not itself a skill."""
    try:
        children = sorted(path for path in directory.iterdir() if path.is_dir() and not path.name.startswith("."))
    except OSError:
        return
    ours = _superevolve_skills(directory)
    for child in children:
        if child.name in ours:
            continue
        if (child / "SKILL.md").is_file():
            yield child
            continue
        try:
            yield from sorted(path for path in child.iterdir() if path.is_dir() and not path.name.startswith(".") and (path / "SKILL.md").is_file())
        except OSError:
            continue


def skills_of(agent: Agent, home: Path, project: Path | None = None) -> list[dict[str, str]]:
    """The skills an agent reads: the project's first (when one is given), then the home
    directory's; a name found again is the one found first, as the agents themselves prefer it."""
    places = [(project / name, "project") for name in agent.project_dirs] if project is not None else []
    places += [(home / name, "user") for name in agent.user_dirs]
    found: dict[str, dict[str, str]] = {}
    for directory, scope in places:
        for folder in _folders(directory):
            skill = read_skill(folder)
            if skill is not None and skill["name"] not in found and len(found) < SKILL_LIMIT:
                found[skill["name"]] = {**skill, "scope": scope}
    return list(found.values())


def machine_name() -> str:
    """This computer's name as its owner reads it: its host name, without the `.local` macOS adds."""
    name = platform.node().removesuffix(".local").strip() or "computer"
    return name[:64]


def report(home: Path, environ: Mapping[str, str], name: str, project: Path | None = None, **found: Any) -> dict[str, Any]:
    """What `se agent connect` sends: the computer's name and its agents, each with its skills."""
    agents = installed(home, environ, **found)
    return {"name": name, "agents": [{"kind": agent.kind, "skills": skills_of(agent, home, project)} for agent in agents]}


"""The agents installed on this computer and the skills each one reads, as `se agent connect` reports
them: for every skill only its name and description (the SKILL.md frontmatter) and where it was
installed from, never its body or files. The icons it sends besides are read in icons.py.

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

- WorkBuddy: `~/.workbuddy` (`~/.workbuddy-ai` for the version outside China) or its app. Skills in
  `~/.workbuddy/skills` (`~/.workbuddy-ai/skills`), and `.workbuddy/skills` of a project. Its own
  documentation names no directory; these are what its users' guides agree on (checked 2026-12-21).

- DeepSeek Harness: `$DSH_HOME` (default `~/.dsh`) or its app. Skills in `$DSH_HOME/skills` and
  `$DSH_AGENTS_HOME/skills` (default `~/.agents/skills`), and `.dsh/skills` and `.agents/skills` of a
  project (the README of its dsh-skill-filesystem package, 0.3.0-rc.4, checked 2026-12-23). It also
  reads a skill that is a single `<name>.md`; those are not reported.

Plugins bring skills too, and only enabled ones count:

- Claude Code: `~/.claude/plugins/installed_plugins.json` names each plugin's directory; a plugin is
  on when `enabledPlugins` of `~/.claude/settings.json` (or of the project's `.claude/settings.json`
  and `.claude/settings.local.json`, which win) says true. Its skills are in `skills/` and in the
  directories the `skills` field of its `.claude-plugin/plugin.json` names, and Claude Code calls
  them `<plugin>:<skill>` (code.claude.com/docs/en/plugins-reference).
- Codex: `$CODEX_HOME/plugins/cache/<marketplace>/<plugin>/<version>/skills`, the newest version, of a
  plugin `[plugins."<plugin>@<marketplace>"]` of `$CODEX_HOME/config.toml` turns on
  (developers.openai.com/codex/plugins).

Where a skill was installed from is its plugin's name, or the GitHub repository (`owner/repo`) the
skills command line recorded for its folder in `~/.agents/.skill-lock.json`
(github.com/vercel-labs/skills). A skill linked from a plugin's `skills/` belongs to that plugin. Any other origin, such as a path on this computer, is not sent.

A skill is a directory holding SKILL.md; a directory without one is looked into once more (Claude
Code keeps the skills of a claude.ai account in `skills/synced/`, Antigravity versioned skills in
`<skill>/<version>/`). The SuperEvolve skills se put into a directory (its
`.superevolve-skills.json` names them), for an agent that takes no plugin, are reported as the plugin
`se` has them, so every agent shows the same one.
"""

from __future__ import annotations

import json
import platform
import re
import shutil
import tomllib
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
# The most of a SKILL.md sent when its owner opens it, in UTF-16 units as the service counts them.
TEXT_LIMIT = 256 * 1024
RECORD = ".superevolve-skills.json"
OURS = "se"
MANIFESTS = (".codex-plugin/plugin.json", ".cursor-plugin/plugin.json", ".claude-plugin/plugin.json", "plugin.json")
LOCK = ".agents/.skill-lock.json"
# A GitHub repository, as the service takes it.
REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+")
REPOSITORY_LIMIT = 141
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
    Agent("workbuddy", "WorkBuddy", (".workbuddy", ".workbuddy-ai"), (), ("WorkBuddy.app",), (".workbuddy/skills", ".workbuddy-ai/skills"), (".workbuddy/skills",)),
    Agent("dsh", "DeepSeek Harness", (".dsh",), (), ("DeepSeek Harness.app",), (".dsh/skills", ".agents/skills"), (".dsh/skills", ".agents/skills")),
)
# Kinds a service may not take yet: it refuses a whole report that names one it does not know.
NEWER_KINDS = frozenset({"dsh"})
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
        moved = {"codex": "CODEX_HOME", "dsh": "DSH_HOME"}.get(agent.kind)
        if moved and environ.get(moved):
            homes.append(Path(environ[moved]))
        if (any(path.is_dir() for path in homes) or any(which(command) for command in agent.commands)
                or any((applications / app).is_dir() for app in agent.apps)):
            found.append(agent)
    return found


def user_dirs(agent: Agent, home: Path, environ: Mapping[str, str]) -> list[Path]:
    """The skills directories of the home directory an agent reads, where its variables move them."""
    if agent.kind == "dsh":
        return [(Path(environ[name]) if environ.get(name) else home / default) / "skills" for name, default in (("DSH_HOME", ".dsh"), ("DSH_AGENTS_HOME", ".agents"))]
    return [home / name for name in agent.user_dirs]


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
    """The skills se put into a directory, by its install record."""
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
    for child in children:
        if (child / "SKILL.md").is_file():
            yield child
            continue
        try:
            yield from sorted(path for path in child.iterdir() if path.is_dir() and not path.name.startswith(".") and (path / "SKILL.md").is_file())
        except OSError:
            continue


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def repositories(home: Path) -> dict[str, str]:
    """The GitHub repository (`owner/repo`) of each skill folder the skills command line installed."""
    lock = _json(home / LOCK)
    skills = lock.get("skills") if isinstance(lock, dict) else None
    found: dict[str, str] = {}
    for folder, entry in (skills.items() if isinstance(skills, dict) else []):
        source = entry.get("source") if isinstance(entry, dict) and entry.get("sourceType") == "github" else None
        if isinstance(source, str) and len(source) <= REPOSITORY_LIMIT and REPOSITORY.fullmatch(source):
            found[folder] = source
    return found


def linked_plugin(folder: Path) -> str | None:
    """The plugin a skill folder is a link into: `<plugin>/skills/<skill>`, named by the plugin's manifest."""
    try:
        if not folder.is_symlink():
            return None
        skills = folder.resolve().parent
    except (OSError, RuntimeError):
        return None
    if skills.name != "skills":
        return None
    for name in MANIFESTS:
        manifest = _json(skills.parent / name)
        plugin = manifest.get("name") if isinstance(manifest, dict) else None
        if isinstance(plugin, str) and plugin.strip():
            return plugin.strip()[:NAME_LIMIT]
    return None


def _enabled_claude_plugins(home: Path, project: Path | None) -> dict[str, bool]:
    """`enabledPlugins` of the settings, the project's over the user's."""
    enabled: dict[str, bool] = {}
    files = [home / ".claude/settings.json"]
    if project is not None:
        files += [project / ".claude/settings.json", project / ".claude/settings.local.json"]
    for path in files:
        data = _json(path)
        plugins = data.get("enabledPlugins") if isinstance(data, dict) else None
        if isinstance(plugins, dict):
            enabled.update({key: value for key, value in plugins.items() if isinstance(key, str) and isinstance(value, bool)})
    return enabled


def inside(root: Path, path: Path) -> bool:
    try:
        return path.resolve().is_relative_to(root.resolve())
    except OSError:
        return False


def claude_plugin_dirs(home: Path, project: Path | None = None) -> list[tuple[Path, str, str]]:
    """The skills directories of the Claude Code plugins that are on: (directory, scope, plugin)."""
    installed_file = _json(home / ".claude/plugins/installed_plugins.json")
    plugins = installed_file.get("plugins") if isinstance(installed_file, dict) else None
    if not isinstance(plugins, dict):
        return []
    enabled = _enabled_claude_plugins(home, project)
    found: list[tuple[Path, str, str]] = []
    for key, installs in plugins.items():
        if not isinstance(key, str) or not enabled.get(key) or not isinstance(installs, list):
            continue
        plugin = key.split("@", 1)[0]
        for install in installs:
            if not isinstance(install, dict) or not isinstance(install.get("installPath"), str):
                continue
            scope = install.get("scope")
            if scope in ("project", "local"):
                if project is None or install.get("projectPath") != str(project):
                    continue
                scope = "project"
            else:
                scope = "user"
            root = Path(install["installPath"])
            dirs = [root / "skills"]
            manifest = _json(root / ".claude-plugin/plugin.json")
            named = manifest.get("skills") if isinstance(manifest, dict) else None
            for entry in [named] if isinstance(named, str) else named if isinstance(named, list) else []:
                if isinstance(entry, str) and inside(root, root / entry):
                    dirs.append(root / entry)
            found += [(directory, scope, plugin) for directory in dirs]
            break
    return found


def _version_key(name: str) -> tuple[Any, ...]:
    return tuple((0, int(part), "") if part.isdigit() else (1, 0, part) for part in re.split(r"[.\-+]", name))


def codex_plugin_dirs(home: Path, environ: Mapping[str, str]) -> list[tuple[Path, str, str]]:
    """The skills directories of the Codex plugins config.toml turns on, the newest version cached."""
    codex = Path(environ["CODEX_HOME"]) if environ.get("CODEX_HOME") else home / ".codex"
    try:
        config = tomllib.loads((codex / "config.toml").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    plugins = config.get("plugins")
    found: list[tuple[Path, str, str]] = []
    for key, value in (plugins.items() if isinstance(plugins, dict) else []):
        if not (isinstance(value, dict) and value.get("enabled") is True and "@" in key):
            continue
        plugin, marketplace = key.split("@", 1)
        base = codex / "plugins/cache" / marketplace / plugin
        if "/" in plugin or "/" in marketplace or ".." in (plugin, marketplace) or not base.is_dir():
            continue
        try:
            versions = sorted((path for path in base.iterdir() if path.is_dir() and not path.name.startswith(".")), key=lambda path: _version_key(path.name))
        except OSError:
            continue
        if versions:
            found.append((versions[-1] / "skills", "user", plugin))
    return found


def plugin_dirs(agent: Agent, home: Path, environ: Mapping[str, str], project: Path | None) -> list[tuple[Path, str, str]]:
    if agent.kind == "claude-code":
        return claude_plugin_dirs(home, project)
    if agent.kind == "codex":
        return codex_plugin_dirs(home, environ)
    return []


def _skills(agent: Agent, home: Path, project: Path | None, environ: Mapping[str, str] | None) -> dict[str, tuple[Path, dict[str, Any]]]:
    """Each skill an agent reads, by name: its folder and what is reported of it."""
    places = [(project / name, "project", "") for name in agent.project_dirs] if project is not None else []
    places += [(directory, "user", "") for directory in user_dirs(agent, home, environ or {})]
    places += plugin_dirs(agent, home, environ or {}, project)
    installed_from = repositories(home)
    found: dict[str, tuple[Path, dict[str, Any]]] = {}
    for directory, scope, given in places:
        ours = set() if given else _superevolve_skills(directory)
        for folder in _folders(directory):
            skill = read_skill(folder)
            if skill is None:
                continue
            plugin = given or (OURS if folder.name in ours else "")
            if plugin:
                skill["name"] = f"{plugin}:{skill['name']}"[:NAME_LIMIT]
            if skill["name"] not in found and len(found) < SKILL_LIMIT:
                entry: dict[str, Any] = {**skill, "scope": scope}
                if plugin:
                    entry["source"] = {"type": "plugin", "name": plugin[:NAME_LIMIT]}
                elif scope == "user" and folder.name in installed_from:
                    entry["source"] = {"type": "repository", "name": installed_from[folder.name]}
                elif scope == "user" and (linked := linked_plugin(folder)):
                    entry["source"] = {"type": "plugin", "name": linked}
                found[skill["name"]] = (folder, entry)
    return found


def skills_of(agent: Agent, home: Path, project: Path | None = None, environ: Mapping[str, str] | None = None) -> list[dict[str, Any]]:
    """The skills an agent reads: the project's first (when one is given), then the home
    directory's, then its plugins' (named `<plugin>:<skill>`); a name found again is the one found
    first, as the agents themselves prefer it."""
    return [entry for _folder, entry in _skills(agent, home, project, environ).values()]


def skill_text(kind: str, name: str, home: Path, project: Path | None = None, environ: Mapping[str, str] | None = None) -> tuple[str, bool] | None:
    """The SKILL.md of one skill an agent here reads, and whether it was cut. The service names the
    agent and the skill; which file that is, is found here as for the report. None when there is no
    such skill, or its SKILL.md is a link to a file outside the skill's folder."""
    agent = next((one for one in AGENTS if one.kind == kind), None)
    found = _skills(agent, home, project, environ).get(name) if agent else None
    if found is None:
        return None
    path = found[0] / "SKILL.md"
    if not inside(found[0], path):
        return None
    try:
        with path.open("rb") as file:
            text = file.read(TEXT_LIMIT * 4 + 1).decode("utf-8", errors="replace").replace("\0", "")
    except OSError:
        return None
    units = text.encode("utf-16-le")
    return units[:TEXT_LIMIT * 2].decode("utf-16-le", errors="ignore"), len(units) > TEXT_LIMIT * 2


def machine_name() -> str:
    """This computer's name as its owner reads it: its host name, without the `.local` macOS adds."""
    name = platform.node().removesuffix(".local").strip() or "computer"
    return name[:64]


def report(home: Path, environ: Mapping[str, str], name: str, project: Path | None = None, **found: Any) -> dict[str, Any]:
    """What `se agent connect` sends: the computer's name and its agents, each with its skills."""
    agents = installed(home, environ, **found)
    return {"name": name, "agents": [{"kind": agent.kind, "skills": skills_of(agent, home, project, environ)} for agent in agents]}


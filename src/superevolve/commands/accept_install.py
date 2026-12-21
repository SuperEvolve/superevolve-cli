"""se evolve accept install: an approved version put where Claude Code, Codex or OpenCode reads it, the
way an evaluation put it in front of the agent, so the version runs as it was scored.

What a bundle holds and where it goes, by target:

  claude    CLAUDE.md, skills/, commands/, hooks/ and settings.json's behavioural keys (BEHAVIOUR), into
            Claude Code's user directory ($CLAUDE_CONFIG_DIR, else ~/.claude) or a project's
            (<project>/CLAUDE.md and <project>/.claude/)
  codex     AGENTS.md and skills/, into Codex's ($CODEX_HOME, else ~/.codex, with the skills in
            ~/.agents/skills) or a project's (<project>/AGENTS.md and <project>/.agents/skills)
  opencode  AGENTS.md, skills/, .opencode/agents|commands|skills and the behavioural settings of
            opencode.json(c) or .opencode/opencode.json(c) (OPENCODE_SETTINGS), into OpenCode's user
            directory ($XDG_CONFIG_HOME/opencode, else ~/.config/opencode: AGENTS.md, agents/, commands/,
            skills/, opencode.json) or a project's (<project>/AGENTS.md, <project>/.opencode/ and
            <project>/opencode.json). This is the evaluation's own placement (SuperEval's Harbor driver,
            super-eval/harbor/src/supereval_harbor/agents/driver.py with drivers/opencode.json, where
            XDG_CONFIG_HOME is the trial's config directory), on OpenCode's documented global and
            project config locations.

Anything else in the bundle is not read by that tool and is listed as left out. Each place gets a
record (RECORD) of the version and of the files and settings `se` put there: installing again does
nothing while the version recorded is the one asked for and its files are all there, which is what
the session service runs before every turn of a conversation on an evolved version (the version's
settings, kept in the record too, are put back when the file was rewritten since). Another version
replaces those files, removes the ones it no longer has, and refuses to overwrite a file or a setting
`se` did not put there (`version_conflict`)."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import tarfile
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from superevolve_sdk import download_accepted_bundle

from ..context import Context
from ..errors import INTEGRITY, REFUSED, USAGE, CliError
from ..i18n import _, ngettext
from ..output import Result

RECORD = ".superevolve-version.json"
TARGETS = {"claude": "Claude Code", "codex": "Codex", "opencode": "OpenCode"}
INSTRUCTIONS = {"claude": "CLAUDE.md", "codex": "AGENTS.md", "opencode": "AGENTS.md"}
# The settings an evaluation carried over from a bundle's settings.json: how the agent behaves, never
# its credentials, its shell or its model provider.
BEHAVIOUR = ("hooks", "permissions", "outputStyle", "alwaysThinkingEnabled", "effortLevel")
# OpenCode's settings files in a bundle, read in this order (a later one's keys win), and what an
# evaluation carries over from them: these fields of each agent and command, and these keys whole.
OPENCODE_FILES = ("opencode.json", "opencode.jsonc", ".opencode/opencode.json", ".opencode/opencode.jsonc")
OPENCODE_SETTINGS = {"agent": ("prompt", "description", "mode", "temperature", "steps", "disable", "permission", "tools"),
                     "command": ("template", "description", "subtask")}
OPENCODE_WHOLE = ("permission", "tools")
SETTINGS_FILES = {"claude": ("settings.json",), "codex": (), "opencode": OPENCODE_FILES}
# A JSONC string, comment or trailing comma (OpenCode's own reading of opencode.jsonc).
_JSONC_COMMENT = re.compile(r'"(?:\\.|[^"\\])*"|//[^\r\n]*|/\*[\s\S]*?\*/')
_JSONC_COMMA = re.compile(r'"(?:\\.|[^"\\])*"|,(?=\s*[}\]])')


@dataclass(frozen=True)
class Places:
    """Where one target reads a version's parts, and where its record is kept."""
    record: Path
    instructions: Path
    dirs: dict[str, Path]
    settings: Path | None


def register(accept: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    install = accept.add_parser("install", parents=[common], help=_("install an approved version into Claude Code, Codex or OpenCode, placed the way the evaluation placed it"))
    install.add_argument("acceptance_id")
    install.add_argument("--target", required=True, choices=tuple(TARGETS), help=_("the agent to install into"))
    install.add_argument("--project", help=_("install into this project directory (project level); by default into the agent's user directory"))
    install.set_defaults(handler=install_command)


def places(context: Context, target: str, project: str | None) -> Places:
    home = Path(context.environ.get("HOME") or context.home)
    if target == "claude":
        if project is not None:
            root = context.path(project)
            config = root / ".claude"
            return Places(config / RECORD, root / "CLAUDE.md", {kind: config / kind for kind in ("skills", "commands", "hooks")}, config / "settings.json")
        config = Path(context.environ.get("CLAUDE_CONFIG_DIR") or home / ".claude")
        return Places(config / RECORD, config / "CLAUDE.md", {kind: config / kind for kind in ("skills", "commands", "hooks")}, config / "settings.json")
    if target == "opencode":
        # Project level: <project>/AGENTS.md, <project>/.opencode/ and <project>/opencode.json.
        root = context.path(project) if project is not None else None
        config = root / ".opencode" if root is not None else Path(context.environ.get("XDG_CONFIG_HOME") or home / ".config") / "opencode"
        dirs = {"skills": config / "skills", **{f".opencode/{kind}": config / kind for kind in ("agents", "commands", "skills")}}
        return Places(config / RECORD, (root or config) / "AGENTS.md", dirs, (root or config) / "opencode.json")
    if project is not None:
        root = context.path(project)
        return Places(root / ".agents" / RECORD, root / "AGENTS.md", {"skills": root / ".agents" / "skills"}, None)
    codex = Path(context.environ.get("CODEX_HOME") or home / ".codex")
    return Places(codex / RECORD, codex / "AGENTS.md", {"skills": home / ".agents" / "skills"}, None)


def read_record(path: Path) -> dict[str, Any] | None:
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        raise CliError("version_record_invalid", _("cannot read {path}: {error}").format(path=path, error=error), USAGE) from error
    if not isinstance(record, dict) or not isinstance(record.get("files"), list) or not isinstance(record.get("settings", []), list):
        raise CliError("version_record_invalid", _("{path} is not a version record se wrote").format(path=path), USAGE)
    return record


def write_whole(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    with os.fdopen(fd, "wb") as file:
        file.write(data)
    os.replace(temporary, path)


def unpack(package: Path, into: Path, acceptance_id: str) -> None:
    try:
        with tarfile.open(package, "r:gz") as archive:
            odd = sorted(member.name for member in archive.getmembers() if not (member.isfile() or member.isdir()))
            if odd:
                raise CliError("version_archive_invalid", _("the bundle of {acceptance} holds entries that are not regular files or directories: {names}").format(
                    acceptance=acceptance_id, names=_(", ").join(odd[:5])), INTEGRITY)
            archive.extractall(into, filter="data")
    except (tarfile.TarError, EOFError, OSError) as error:
        raise CliError("version_archive_invalid", _("cannot unpack the bundle of {acceptance}: {error}").format(acceptance=acceptance_id, error=error), INTEGRITY) from error


def left_out(bundle: Path, read: set[str]) -> list[str]:
    """The bundle's entries the target does not read: top-level ones, and inside a directory it reads
    only part of (.opencode), the ones it does not read there."""
    left: list[str] = []

    def walk(directory: Path, prefix: str) -> None:
        for entry in sorted(directory.iterdir()):
            name = prefix + entry.name
            if name in read:
                continue
            if entry.is_dir() and any(path.startswith(name + "/") for path in read):
                walk(entry, name + "/")
            else:
                left.append(name)

    walk(bundle, "")
    return left


def plan(bundle: Path, target: str, where: Places, acceptance_id: str) -> tuple[dict[Path, Path], dict[str, int], list[str]]:
    """Each file to put down (its place: the bundle's file), how many of each kind, and the bundle's
    entries this target does not read. Two of the bundle's files bound for one place (OpenCode reads
    skills/ and .opencode/skills/ into one directory) are refused: one would hide the other."""
    instructions = INSTRUCTIONS[target]
    files: dict[Path, Path] = {}
    counts: dict[str, int] = {}
    if (bundle / instructions).is_file():
        files[where.instructions] = bundle / instructions
        counts["instructions"] = 1
    for kind, place in where.dirs.items():
        source = bundle / kind
        if not source.is_dir():
            continue
        for file in sorted(p for p in source.rglob("*") if p.is_file()):
            destination = place / file.relative_to(source)
            if destination in files:
                raise CliError("version_archive_invalid", _("{first} and {second} in the bundle of {acceptance} would both be installed as {path}").format(
                    first=files[destination].relative_to(bundle), second=file.relative_to(bundle), acceptance=acceptance_id, path=destination), INTEGRITY)
            files[destination] = file
        # Skills count by their directories, the rest by file.
        name = Path(kind).name
        found = (len({p.relative_to(source).parts[0] for p in source.rglob("*") if p.is_file()}) if name == "skills"
                 else sum(1 for p in source.rglob("*") if p.is_file()))
        counts[name] = counts.get(name, 0) + found
    return files, counts, left_out(bundle, {instructions, *where.dirs, *SETTINGS_FILES[target]})


def _settings_file(bundle: Path, name: str, acceptance_id: str) -> dict[str, Any]:
    path = bundle / name
    try:
        raw = path.read_text(encoding="utf-8")
        if name.endswith(".jsonc"):
            raw = _JSONC_COMMA.sub(lambda m: m[0] if m[0][0] == '"' else "", _JSONC_COMMENT.sub(lambda m: m[0] if m[0][0] == '"' else " ", raw))
        value = json.loads(raw)
    except (OSError, ValueError) as error:
        raise CliError("version_archive_invalid", _("cannot read the {name} of {acceptance}: {error}").format(name=name, acceptance=acceptance_id, error=error), INTEGRITY) from error
    if not isinstance(value, dict):
        raise CliError("version_archive_invalid", _("the {name} of {acceptance} is not a JSON object").format(name=name, acceptance=acceptance_id), INTEGRITY)
    return value


def _opencode_settings(value: dict[str, Any], name: str, acceptance_id: str) -> dict[str, Any]:
    """What an evaluation carries over from one OpenCode settings file (OPENCODE_SETTINGS, OPENCODE_WHOLE)."""
    def entries(key: str) -> dict[str, Any]:
        if not isinstance(value[key], dict) or not all(isinstance(item, dict) for item in value[key].values()):
            raise CliError("version_archive_invalid", _("{key} in the {name} of {acceptance} is not an object of objects").format(
                key=key, name=name, acceptance=acceptance_id), INTEGRITY)
        return value[key]

    projected = {key: {ident: {field: item[field] for field in fields if field in item} for ident, item in entries(key).items()}
                 for key, fields in OPENCODE_SETTINGS.items() if key in value}
    for key in OPENCODE_WHOLE:
        if key in value:
            if not isinstance(value[key], dict):
                raise CliError("version_archive_invalid", _("{key} in the {name} of {acceptance} is not an object").format(
                    key=key, name=name, acceptance=acceptance_id), INTEGRITY)
            projected[key] = value[key]
    return projected


def bundle_settings(bundle: Path, target: str, acceptance_id: str) -> dict[str, Any]:
    """The settings the target's settings file gets from the bundle, as an evaluation read them."""
    wanted: dict[str, Any] = {}
    for name in SETTINGS_FILES[target]:
        if not (bundle / name).is_file():
            continue
        value = _settings_file(bundle, name, acceptance_id)
        wanted |= _opencode_settings(value, name, acceptance_id) if target == "opencode" else {key: value[key] for key in BEHAVIOUR if key in value}
    return wanted


def current_settings(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        raise CliError("version_conflict", _("cannot read {path}, so this version's settings cannot be merged into it: {error}").format(path=path, error=error), REFUSED) from error
    if not isinstance(value, dict):
        raise CliError("version_conflict", _("{path} is not a JSON object, so this version's settings cannot be merged into it").format(path=path), REFUSED)
    return value


def kind_count(kind: str, count: int) -> str:
    if kind == "instructions":
        return _("instructions")
    if kind == "skills":
        return ngettext("{count} skill", "{count} skills", count).format(count=count)
    if kind == "commands":
        return ngettext("{count} command", "{count} commands", count).format(count=count)
    if kind == "agents":
        return ngettext("{count} agent", "{count} agents", count).format(count=count)
    return ngettext("{count} hook", "{count} hooks", count).format(count=count)


def summary(counts: dict[str, int], settings: list[str]) -> str:
    parts = [kind_count(kind, count) for kind, count in counts.items() if count]
    if settings:
        parts.append(ngettext("{count} setting", "{count} settings", len(settings)).format(count=len(settings)))
    return _(", ").join(parts) or _("no files to install")


async def install_command(context: Context, args: argparse.Namespace) -> Result:
    target, acceptance_id = args.target, args.acceptance_id
    where = places(context, target, args.project)
    before = read_record(where.record)
    shown = str(where.record.parent)
    if before is not None and before.get("acceptance_id") == acceptance_id and all(Path(f).is_file() for f in before["files"]):
        # The version's settings put back where something rewrote the file since (the session service
        # writes the driver's own settings.json before every turn), from the record: nothing fetched.
        kept = before.get("settings_values")
        if where.settings is not None and isinstance(kept, dict) and kept:
            present = current_settings(where.settings)
            if any(present.get(key) != value for key, value in kept.items()):
                write_whole(where.settings, (json.dumps({**present, **kept}, ensure_ascii=False, indent=2) + "\n").encode())
        line = _("{target} ({path}) already has {acceptance} installed").format(target=TARGETS[target], path=shown, acceptance=acceptance_id)
        return Result(data={**before, "installed": False}, lines=[line], brief=acceptance_id)
    ours = set(before["files"]) if before is not None else set()
    our_settings = set(before.get("settings", [])) if before is not None else set()
    with tempfile.TemporaryDirectory(prefix="se-version-") as scratch:
        package = Path(scratch) / "bundle.tar.gz"
        async with context.client() as client:
            digest = await download_accepted_bundle(client, acceptance_id, package)
        bundle = Path(scratch) / "bundle"
        unpack(package, bundle, acceptance_id)
        files, counts, left = plan(bundle, target, where, acceptance_id)
        wanted = bundle_settings(bundle, target, acceptance_id) if where.settings is not None else {}
        existing = current_settings(where.settings) if wanted and where.settings is not None else {}
        clashes = sorted(str(p) for p in files if p.exists() and str(p) not in ours)
        clashes += sorted(_("{key} in {path}").format(key=key, path=where.settings) for key in wanted if key in existing and key not in our_settings)
        if clashes:
            message = (_("se did not install these, so it will not overwrite them: {paths} and more (nothing was changed)") if len(clashes) > 5
                       else _("se did not install these, so it will not overwrite them: {paths} (nothing was changed)"))
            raise CliError("version_conflict", message.format(paths=_(", ").join(clashes[:5])),
                           REFUSED, extra={"hint": _("install somewhere else (--project <directory>), or move them away first")})
        # The record first names every file this install may leave, so a retry after a failure part
        # way knows them as its own.
        names = sorted(str(p) for p in files)
        write_whole(where.record, json.dumps({"acceptance_id": None, "files": sorted(ours | set(names)), "settings": sorted(our_settings | set(wanted))}).encode())
        for place, source in files.items():
            place.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, place)
            shutil.copymode(source, place)
        for old in ours - set(names):
            Path(old).unlink(missing_ok=True)
        if where.settings is not None and (wanted or our_settings):
            merged = current_settings(where.settings)
            for key in our_settings - set(wanted):
                merged.pop(key, None)
            merged.update(wanted)
            write_whole(where.settings, (json.dumps(merged, ensure_ascii=False, indent=2) + "\n").encode())
    record = {"acceptance_id": acceptance_id, "sha256": digest, "target": target, "files": names, "settings": sorted(wanted), "settings_values": wanted,
              "installed_at": datetime.now(UTC).isoformat()}
    write_whole(where.record, (json.dumps(record, ensure_ascii=False, indent=2) + "\n").encode())
    lines = [_("Installed {acceptance} into {target} ({path}): {summary}").format(acceptance=acceptance_id, target=TARGETS[target], path=shown, summary=summary(counts, sorted(wanted)))]
    if left:
        lines.append(_("Not installed, as {target} does not read them: {names}").format(target=TARGETS[target], names=_(", ").join(left)))
    return Result(data={**record, "installed": True, "left_out": left}, lines=lines, brief=acceptance_id)

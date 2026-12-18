"""se evolve accept install: an approved version put where Claude Code or Codex reads it, the way an
evaluation put it in front of the agent, so the version runs as it was scored.

What a bundle holds and where it goes, by target:

  claude  CLAUDE.md, skills/, commands/, hooks/ and settings.json's behavioural keys (BEHAVIOUR), into
          Claude Code's user directory ($CLAUDE_CONFIG_DIR, else ~/.claude) or a project's
          (<project>/CLAUDE.md and <project>/.claude/)
  codex   AGENTS.md and skills/, into Codex's ($CODEX_HOME, else ~/.codex, with the skills in
          ~/.agents/skills) or a project's (<project>/AGENTS.md and <project>/.agents/skills)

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
TARGETS = {"claude": "Claude Code", "codex": "Codex"}
# The settings an evaluation carried over from a bundle's settings.json: how the agent behaves, never
# its credentials, its shell or its model provider.
BEHAVIOUR = ("hooks", "permissions", "outputStyle", "alwaysThinkingEnabled", "effortLevel")


@dataclass(frozen=True)
class Places:
    """Where one target reads a version's parts, and where its record is kept."""
    record: Path
    instructions: Path
    dirs: dict[str, Path]
    settings: Path | None


def register(accept: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    install = accept.add_parser("install", parents=[common], help=_("install an approved version into Claude Code or Codex, placed the way the evaluation placed it"))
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


def plan(bundle: Path, target: str, where: Places) -> tuple[dict[Path, Path], dict[str, int], list[str]]:
    """Each file to put down (its place: the bundle's file), how many of each kind, and the bundle's
    top-level entries this target does not read."""
    instructions = "CLAUDE.md" if target == "claude" else "AGENTS.md"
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
            files[place / file.relative_to(source)] = file
        # Skills count by their directories, the rest by file.
        counts[kind] = len({p.relative_to(source).parts[0] for p in source.rglob("*") if p.is_file()}) if kind == "skills" else sum(1 for p in source.rglob("*") if p.is_file())
    read = {instructions, *where.dirs, *(["settings.json"] if where.settings is not None else [])}
    left = sorted(entry.name for entry in bundle.iterdir() if entry.name not in read)
    return files, counts, left


def bundle_settings(bundle: Path, acceptance_id: str) -> dict[str, Any]:
    path = bundle / "settings.json"
    if not path.is_file():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise CliError("version_archive_invalid", _("cannot read the settings.json of {acceptance}: {error}").format(acceptance=acceptance_id, error=error), INTEGRITY) from error
    if not isinstance(value, dict):
        raise CliError("version_archive_invalid", _("the settings.json of {acceptance} is not a JSON object").format(acceptance=acceptance_id), INTEGRITY)
    return {key: value[key] for key in BEHAVIOUR if key in value}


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
        files, counts, left = plan(bundle, target, where)
        wanted = bundle_settings(bundle, acceptance_id) if where.settings is not None else {}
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

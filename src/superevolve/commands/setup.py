"""se agent setup: the plugin of this binary release put into every agent on the computer.

Claude Code and Codex take the whole plugin through their own command line. Every other agent, and
those two when only their app is here, get the skills in a skills directory of their own. Then the
skills an older `se skill install` left beside a plugin are removed, by its record and nothing else,
and `se` in ~/.local/bin points here (not on Windows, which has no such place).

The website's installer runs it, and so does `se update`, with `--installed`: only the agents that
have se already, so one the person took se out of stays without it.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path
from typing import Any

from .. import __version__, plugin
from ..context import Context
from ..errors import FAILED, REFUSED, CliError
from ..i18n import _, ngettext
from ..local_agents import Agent, installed, user_dirs
from ..output import Result
from .skills import RECORD, Bundle, place, plan, read_record, skills_in

PLUGIN = "se@superevolve"
MARKETPLACE = "superevolve"
# Agents that take a plugin, and the command that does it.
COMMANDS = {"claude-code": "claude", "codex": "codex"}
# Where `se skill install` of se before 0.4.7 put its skills.
FORMER = (".claude/skills", ".agents/skills", ".cursor/skills")


def register(sub: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    setup = sub.add_parser("setup", parents=[common], help=_("put se and its skills into the agents on this computer"), description=_(
        "Installs this se as a plugin in Claude Code and Codex, puts its skills into the skills directory of the other agents found here, and points the se in "
        "~/.local/bin to it. Run again, it changes only what is out of date."))
    setup.add_argument("--installed", action="store_true", help=argparse.SUPPRESS)
    setup.set_defaults(handler=setup_command)


def _directory(agent: Agent, context: Context) -> Path:
    """The skills directory of the agent's own: the first it reads whose agent directory is here."""
    found = user_dirs(agent, context.home, context.environ)
    return next((path for path in found if path.parent.is_dir()), found[0])


def _has(agent: Agent, context: Context) -> bool:
    """Whether se is in that agent already."""
    known = {"codex": Path(context.environ.get("CODEX_HOME") or context.home / ".codex") / "config.toml",
             "claude-code": Path(context.environ.get("CLAUDE_CONFIG_DIR") or context.home / ".claude") / "plugins/installed_plugins.json"}.get(agent.kind)
    if known and known.is_file() and f'"{PLUGIN}"' in known.read_text(encoding="utf-8", errors="replace"):
        return True
    return read_record(_directory(agent, context)) is not None


def _run(context: Context, *command: str) -> str | None:
    """Runs one command of an agent; what it said when it failed."""
    try:
        ran = context.runner(list(command))
    except OSError as error:
        return str(error)
    return None if ran.returncode == 0 else (ran.stderr or ran.stdout).strip() or f"exit {ran.returncode}"


def _claude(context: Context, claude: str, root: Path) -> str | None:
    # `install` leaves a version that is there as it is, and only `update` moves it.
    return (_run(context, claude, "plugin", "marketplace", "add", str(root)) or _run(context, claude, "plugin", "install", PLUGIN)
            or _run(context, claude, "plugin", "update", PLUGIN))


def _codex(context: Context, codex: str, root: Path) -> str | None:
    # Codex refuses a marketplace of the same name at another path: an older version's gives way.
    if _run(context, codex, "plugin", "marketplace", "add", str(root)):
        _run(context, codex, "plugin", "marketplace", "remove", MARKETPLACE)
        if failed := _run(context, codex, "plugin", "marketplace", "add", str(root)):
            return failed
    return _run(context, codex, "plugin", "add", PLUGIN)


def _clear(directory: Path) -> list[str]:
    """Removes the skills an older se put into a directory, as its record names them."""
    record = read_record(directory)
    if record is None:
        return []
    for name in record["skills"]:
        if (directory / name).is_dir() and not (directory / name).is_symlink():
            shutil.rmtree(directory / name)
    (directory / RECORD).unlink()
    return list(record["skills"])


def _link(context: Context, exe: Path) -> tuple[Path, bool]:
    """Points ~/.local/bin/se here, unless what is there is another se's (uv tool's, pipx's): the
    `se` a terminal finds, and whether it is this one."""
    link = context.home / ".local/bin/se"
    ours = plugin.base(context.home, context.environ)
    # Resolved, for a home that is itself behind a link: the program knows its real path only.
    if link.is_symlink() and (link.parent / link.readlink()).resolve().is_relative_to(ours.resolve()) or not (link.exists() or link.is_symlink()):
        link.parent.mkdir(parents=True, exist_ok=True)
        fresh = link.with_name(f".se.{exe.parent.parent.name}")
        fresh.unlink(missing_ok=True)
        fresh.symlink_to(exe)
        fresh.replace(link)
    return link, link.resolve() == exe.resolve()


def agent_lines(agents: list[dict[str, Any]]) -> list[str]:
    """Which agents have se now, one to a line, then those that did not take it and why."""
    ready = [item["label"] for item in agents if not item["error"]]
    lines = [ngettext("✓ se is in {count} agent", "✓ se is in {count} agents", len(ready)).format(count=len(ready)), *(f"    {label}" for label in ready)] if ready else []
    return lines + [_("✗ {agent} did not take it: {reason}").format(agent=item["label"], reason=item["error"]) for item in agents if item["error"]]


async def setup_command(context: Context, args: argparse.Namespace) -> Result:
    root = plugin.root()
    if root is None or not (root / ".claude-plugin/marketplace.json").is_file():
        raise CliError("setup_needs_plugin", _("this se was installed from source, without the skills. Get both from the website, or add only the plugin: claude plugin marketplace add SuperEvolve/superevolve-cli && claude plugin install se@superevolve (Codex: codex plugin marketplace add SuperEvolve/superevolve-cli && codex plugin add se@superevolve)"), REFUSED)
    if "/plugins/cache/" in root.as_posix():
        raise CliError("setup_needs_plugin", _("this se is an agent's own copy of the plugin: run the se in {path} instead").format(
            path=plugin.base(context.home, context.environ)), REFUSED)
    bundle = Bundle(root, f"se {__version__}", None, None)
    skills = skills_in(bundle)
    done: list[dict[str, Any]] = []
    for agent in installed(context.home, context.environ, which=lambda name: shutil.which(name, path=context.environ.get("PATH"))):
        if args.installed and not _has(agent, context):
            continue
        command = COMMANDS.get(agent.kind)
        found = shutil.which(command, path=context.environ.get("PATH")) if command else None
        entry: dict[str, Any] = {"kind": agent.kind, "label": agent.label}
        try:
            if found:
                failed = (_claude if agent.kind == "claude-code" else _codex)(context, found, root)
                entry.update(plugin=True)
            else:
                directory, failed = _directory(agent, context), None
                entry.update(plugin=False, directory=str(directory))
                place(directory, plan(directory, skills), skills, bundle, "plugin")
        except (CliError, OSError) as error:
            failed = str(error)
        done.append({**entry, "error": failed})
    ready = [item for item in done if not item["error"]]
    kept = {item.get("directory") for item in done}
    # What an older se put beside a plugin stays until every agent has the new one.
    removed = {} if len(ready) < len(done) else {
        str(directory): names for directory in (context.home / name for name in FORMER) if str(directory) not in kept and (names := _clear(directory))}
    exe = plugin.program(root)
    on_path = None
    lines = agent_lines(done) or [_("No agent found on this computer to put se into.")]
    lines += [_("Removed the skills an older se installed in {directory}").format(directory=directory) for directory in removed]
    if sys.platform != "win32":
        link, mine = _link(context, exe)
        on_path = str(link) if mine else None
        if not mine:
            lines.append(_("{path} is another se and was left as it is; this one is {exe}").format(path=link, exe=exe))
        elif str(link.parent) not in (context.environ.get("PATH") or "").split(":"):
            lines.append(_("{path} is not on PATH: add it to run se in a terminal").format(path=link.parent))
    if ready:
        lines.append(_("Start a new session in your agents to use its skills."))
    return Result(data={"version": __version__, "root": str(root), "agents": done, "removed": removed, "se": str(exe), "on_path": on_path},
                  lines=lines, brief=str(len(ready)), exit_code=FAILED if done and not ready else 0)

"""An agent of this computer answers the questions of a saved table: one fresh session for each question.

`se` starts the agent's own command line, so what ran is known here and is not what the agent says of itself. A session
gets the question and nothing else: an empty directory, no earlier conversation, no answer, no key of SuperEvolve."""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import re
import shutil
import signal
import sys
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .errors import CliError, invalid_input
from .i18n import _
from .local_agents import AGENTS, LABELS, _skills, frontmatter, read_skill

AT_ONCE = 4
PATIENCE = 900.0  # Seconds a question may take.
FILES = 50  # The most files taken from one answer.
# What the session of the agent that called se leaves in the environment; a new session must not take itself for it.
SESSION = ("CLAUDECODE", "CLAUDE_CODE_", "CLAUDE_PID", "CLAUDE_EFFORT", "CODEX_THREAD_ID", "CODEX_SANDBOX", "SE_")
SAVED = ".config/superevolve/comparisons"  # Where the answers of every saved table are.
KEPT = ("CLAUDE_CODE_USE_", "CLAUDE_CODE_OAUTH_TOKEN")


@dataclass
class Said:
    """What one session came to."""
    reply: str = ""
    model: str = ""
    error: str = ""
    files: list[dict[str, str]] = field(default_factory=list)


@dataclass(frozen=True)
class Launcher:
    programs: tuple[str, ...]  # A name on PATH, or where an app keeps its own.
    skills: str  # Where a project keeps skills.
    call: Callable[[str], str]  # How a prompt names the skill to use.
    command: Callable[[str, str | None, Path, bool], list[str]]
    read: Callable[[str, Path], Said]
    tells_model: bool


def _lines(printed: str) -> list[dict]:
    found = []
    for line in printed.splitlines():
        with contextlib.suppress(ValueError):
            if isinstance(one := json.loads(line), dict):
                found.append(one)
    return found


def _claude_command(program: str, model: str | None, last: Path, old: bool) -> list[str]:
    # Commands run in Claude Code's own sandbox: nobody is there to approve them, and they may not read the saved answers.
    settings = {"sandbox": {"enabled": True, "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False, "failIfUnavailable": True, "filesystem": {"denyRead": ["~/.config/superevolve"]}},
                "permissions": {"deny": ["Read(~/.config/superevolve/**)"]}}
    return [program, "-p", "--output-format", "stream-json", "--verbose", "--no-session-persistence", "--permission-mode", "acceptEdits", "--settings", json.dumps(settings),
            *(["--model", model] if model else [])]


def _claude_read(printed: str, last: Path) -> Said:
    said = Said(error=_("it ended without an answer"))
    for one in _lines(printed):
        if one.get("type") == "system" and one.get("subtype") == "init":
            said.model = str(one.get("model") or "")
        if one.get("type") == "result":
            text = str(one.get("result") or "")
            said.reply, said.error = ("", text or str(one.get("subtype"))) if one.get("is_error") or one.get("subtype") != "success" else (text, "")
    return said


def _codex_command(program: str, model: str | None, last: Path, old: bool) -> list[str]:
    # A profile keeps commands from the saved answers. Codex passes over it where its config sets the older sandbox (developers.openai.com/codex/permissions).
    kept = ["-s", "workspace-write"] if old else ["-c", 'default_permissions="se-run"', "-c", 'permissions.se-run={extends=":workspace",filesystem={"~/.config/superevolve"="deny"}}']
    return [program, "exec", "--json", "--ephemeral", "--skip-git-repo-check", *kept, "-o", str(last), *(["-m", model] if model else []), "-"]


def _old_sandbox(home: Path, environ: Mapping[str, str]) -> bool:
    try:
        config = tomllib.loads((Path(environ.get("CODEX_HOME") or home / ".codex") / "config.toml").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return "sandbox_mode" in config or "profile" in config


def _saw(printed: str, home: Path) -> bool:
    """Whether a session came upon the saved tables: their directory, or the name of a file in it."""
    place = home / SAVED
    return SAVED in printed or place.is_dir() and any(len(one.stem) >= 32 and one.stem in printed for one in place.iterdir())


def _codex_read(printed: str, last: Path) -> Said:
    error = _("it ended without an answer")
    for one in _lines(printed):
        if one.get("type") in ("error", "turn.failed"):
            told = one.get("message") or (one.get("error") or {}).get("message") or error
            with contextlib.suppress(ValueError, TypeError, AttributeError):
                told = json.loads(told)["error"]["message"]
            error = str(told)
        if one.get("type") == "turn.completed":
            return Said(reply=last.read_text(encoding="utf-8") if last.is_file() else "")
    return Said(error=error)


LAUNCHERS: dict[str, Launcher] = {
    "claude-code": Launcher(("claude",), ".claude/skills", lambda name: f"/{name}", _claude_command, _claude_read, True),
    "codex": Launcher(("codex", "/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex"), ".agents/skills",
                      lambda name: f"${name}", _codex_command, _codex_read, False),
}


def child_environment(environ: Mapping[str, str]) -> dict[str, str]:
    return {key: value for key, value in environ.items() if not key.startswith(SESSION) or key.startswith(KEPT)}


async def _run(command: list[str], where: Path, environ: Mapping[str, str], prompt: str, patience: float) -> tuple[int, str, str]:
    process = await asyncio.create_subprocess_exec(*command, cwd=where, env=dict(environ), stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                                                   stderr=asyncio.subprocess.PIPE, start_new_session=sys.platform != "win32")
    try:
        out, err = await asyncio.wait_for(process.communicate(prompt.encode()), patience)
    except BaseException:  # Also when se itself is interrupted: no agent goes on by itself.
        with contextlib.suppress(ProcessLookupError):
            if sys.platform == "win32":
                process.kill()
            else:
                os.killpg(process.pid, signal.SIGKILL)
        await process.wait()
        raise
    return process.returncode or 0, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")


async def _version(program: str, where: Path, environ: Mapping[str, str]) -> tuple[int, ...]:
    with contextlib.suppress(OSError, TimeoutError):
        _code, out, _err = await _run([program, "--version"], where, environ, "", 20)
        if found := re.search(r"\d+(?:\.\d+)+", out):
            return tuple(int(part) for part in found[0].split("."))
    return ()


async def program_of(kind: str, where: Path, environ: Mapping[str, str]) -> str:
    """The program to start: the one its variable names, else the newest there is. An app updates its own and leaves an older one on PATH."""
    variable = f"SE_{kind.upper().replace('-', '_')}_PROGRAM"
    if named := environ.get(variable):
        if found := shutil.which(named, path=environ.get("PATH")):
            return found
        raise invalid_input(_("{variable} names no program: {program}").format(variable=variable, program=named))
    found = [path for one in LAUNCHERS[kind].programs if (path := shutil.which(one, path=environ.get("PATH")))]
    if not found:
        raise CliError("agent_missing", _("The command line of {agent} is not on this computer. Install it and sign in, then run this again.").format(agent=LABELS[kind]), 2)
    if len(found) == 1:
        return found[0]
    ages = [await _version(path, where, environ) for path in found]
    return found[ages.index(max(ages))]


def _text(folder: Path) -> bytes:
    try:
        return (folder / "SKILL.md").read_bytes()
    except OSError:
        return b""


def skill_of(kind: str, given: str, cwd: Path, home: Path, environ: Mapping[str, str]) -> tuple[str, str, Path | None]:
    """A skill by its directory or its name: what to call it, what to show of it, and the directory to give a session,
    None when the agent reads it by itself already."""
    agents = sorted(AGENTS, key=lambda one: one.kind != kind)
    own = _skills(agents[0], home, None, environ)
    folder = (cwd / Path(given).expanduser()).resolve()
    if (folder / "SKILL.md").is_file():
        skill = read_skill(folder) or {}
        name = skill.get("name") or folder.name
    else:
        name = given
        if name in own:
            return name, _shown(name, own[name][0]), None
        found = next((places[name] for agent in agents if name in (places := _skills(agent, home, cwd, environ))), None)
        if not found:
            raise invalid_input(_("No such skill on this computer: {name}. Give its name, or the directory of its SKILL.md.").format(name=given))
        folder, name = found[0], name.rpartition(":")[2]
    if not re.fullmatch(r"[\w.-]+", name) or name.startswith("."):
        raise invalid_input(_("A skill's name has only letters, digits, dots and hyphens: {name}").format(name=name))
    if name in own:
        if _text(own[name][0]) != _text(folder):
            raise invalid_input(_("{agent} has another skill named {name} installed, and would read that one. Rename one of them.").format(agent=LABELS[kind], name=name))
        return name, _shown(name, folder), None
    return name, _shown(name, folder), folder


def _shown(name: str, folder: Path) -> str:
    version = frontmatter(_text(folder).decode("utf-8", "replace")).get("version", "").strip()
    return f"{name} {version}" if version else name


def _left(where: Path, said: Said) -> None:
    """The files the session left, but hidden ones: among those is the skill it was given."""
    for path in sorted(where.rglob("*")):
        inside = path.relative_to(where)
        if path.is_file() and not path.is_symlink() and not any(part.startswith(".") for part in inside.parts):
            said.files.append({"path": str(path), "name": inside.as_posix()})
    if len(said.files) > FILES:
        said.error = _("it left {count} files, more than the {most} a cell takes").format(count=len(said.files), most=FILES)


def _pair(reply: str) -> dict[str, str]:
    """A reply that is one row of two cells of a Markdown table is a name and what is said of it."""
    rows = [line.strip() for line in reply.strip().splitlines()]
    if len(rows) == 3 and re.fullmatch(r"[|:\s-]+", rows[1]):
        rows = rows[2:]
    if len(rows) == 1 and rows[0].startswith("|") and rows[0].endswith("|"):
        cells = [one.strip() for one in re.split(r"(?<!\\)\|", rows[0][1:-1])]
        if len(cells) == 2 and all(cells):
            return {"reply": cells[0], "description": cells[1]}
    return {"reply": reply.strip()}


async def answer(kind: str, questions: list[dict[str, str]], work: Path, *, home: Path, cwd: Path, environ: Mapping[str, str], skill: str | None, model: str | None,
                 paired: bool, tell: Callable[[str], None], patience: float = PATIENCE) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """The answers as `se eval table` takes them, and why each question without one has none."""
    launcher, clean = LAUNCHERS[kind], child_environment(environ)
    if not model and not launcher.tells_model:
        raise invalid_input(_("{agent} does not say which model it uses: give one with --model").format(agent=LABELS[kind]))
    program = await program_of(kind, work, environ)
    name, shown, folder = skill_of(kind, skill, cwd, home, environ) if skill else ("", "", None)
    old = _old_sandbox(home, environ)
    turn, finished = asyncio.Semaphore(AT_ONCE), 0

    async def one(number: int, question: dict[str, str]) -> Said:
        nonlocal finished
        where, last = work / str(number), work / f"{number}.last"
        where.mkdir()
        if folder:
            shutil.copytree(folder, where / launcher.skills / name)
        async with turn:
            try:
                code, out, err = await _run(launcher.command(program, model, last, old), where, clean, f"{launcher.call(name)} {question['task']}" if name else question["task"], patience)
                said = launcher.read(out, last)
                if code and not said.error:
                    said.error = _("it ended with {code}").format(code=code)
                if said.error and not _lines(out) and err.strip():
                    said.error = err.strip().splitlines()[-1]
                if _saw(out, home) and SAVED not in question["task"]:  # Not every agent's sandbox keeps a session from reading them.
                    said = Said(error=_("it looked into the saved tables, where the answers are"))
            except TimeoutError:
                said = Said(error=_("it took longer than {minutes} minutes").format(minutes=round(patience / 60)))
            except OSError as error:
                said = Said(error=str(error))
        if not said.error:
            _left(where, said)
            if not said.reply.strip() and not said.files:
                said.error = _("it ended without an answer")
        finished += 1
        tell(f"{finished}/{len(questions)} {question['case']}{': ' + said.error if said.error else ''}")
        return said

    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(one(number, question)) for number, question in enumerate(questions, 1)]
    told = [(question["case"], task.result()) for question, task in zip(questions, tasks, strict=True)]
    failed = [{"case": case, "reason": said.error[:500]} for case, said in told if said.error]
    if len(failed) == len(told):
        message = _("{agent} answered no question: {reason}").format(agent=LABELS[kind], reason=failed[0]["reason"])
        if "not permitted" in failed[0]["reason"]:
            message += " " + _("The sandbox of the agent that ran se does not let it start another one: have this command approved to run outside the sandbox.")
        raise CliError("agent_failed", message, 5, extra={"failed": failed})
    used = sorted({said.model for _case, said in told if said.model and not said.error})
    if len(used) > 1:
        raise CliError("agent_failed", _("The questions were answered by different models: {models}").format(models=", ".join(used)), 5)
    answers = [{"case": case, **(_pair(said.reply) if paired else {"reply": said.reply.strip()}), **({"files": said.files} if said.files else {})} for case, said in told if not said.error]
    run = {"id": f"{kind}-{datetime.now(UTC):%Y%m%dT%H%M%S%f}", "model": used[0] if used else model or "", "harness": LABELS[kind], "prompt": shown or _("no skill")}
    return {"run": run, "answers": answers}, failed

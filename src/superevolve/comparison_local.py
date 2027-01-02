"""An agent of this computer answers the questions of a saved table: one fresh session for each question.

`se` starts the agent's own command line, so what ran is known here and is not what the agent says of itself. A session
gets the question and nothing else: an empty directory, no earlier conversation, no answer, no key of SuperEvolve."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import sys
import tempfile
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .comparison_models import CHAT, lent, refused
from .errors import CliError, invalid_input
from .i18n import _
from .local_agents import AGENTS, Agent, _skills, frontmatter, read_skill
from .make_names import model_name

AT_ONCE = 4
PATIENCE = 900.0  # Seconds a question may take.
FILES = 50  # The most files taken from one answer.
# What the session of the agent that called se leaves in the environment; a new session must not take itself for it.
SESSION = ("CLAUDECODE", "CLAUDE_CODE_", "CLAUDE_PID", "CLAUDE_EFFORT", "CODEX_THREAD_ID", "CODEX_SANDBOX", "CODEBUDDY_", "WORKBUDDY_", "OPENCODE", "SE_")
SAVED = (".config/superevolve/tables", ".config/superevolve/comparisons")  # Where the answers of tables are, and were up to 0.6.
KEPT = ("CLAUDE_CODE_USE_", "CLAUDE_CODE_OAUTH_TOKEN", "OPENCODE_CONFIG")


@dataclass
class Said:
    """What one session came to."""
    reply: str = ""
    model: str = ""
    error: str = ""
    files: list[dict[str, str]] = field(default_factory=list)


@dataclass(frozen=True)
class Launcher:
    reads: Agent  # What its command line is called, and the skills it reads by itself.
    programs: tuple[str, ...]  # A name on PATH, or where an app keeps its own.
    skills: str  # Where a project keeps skills.
    call: Callable[[str], str]  # How a prompt names the skill to use.
    command: Callable[[str, str | None, Path, bool], list[str]]
    read: Callable[[str, Path], Said]
    tells_model: bool
    writes: tuple[str, ...] | None = None  # For an agent without a sandbox of its own, which gets one here: where it keeps its state, in the home directory.
    lent: Callable[[str, str, str, Path], dict[str, str | None]] | None = None  # The variables that have it call a model of the platform, None for one to take away.
    borrows: bool = False  # It answers with a model of the platform only.
    speaks: str = CHAT  # How it calls a model.
    settings: tuple[tuple[str, str], ...] = ()  # Variables that set it up for a session nobody watches.


def _lines(printed: str) -> list[dict]:
    found = []
    for line in printed.splitlines():
        with contextlib.suppress(ValueError):
            if isinstance(one := json.loads(line), dict):
                found.append(one)
    return found


def _claude_command(program: str, model: str | None, last: Path, old: bool, confined: bool) -> list[str]:
    # Commands run in Claude Code's own sandbox: nobody is there to approve them, and they may not read the saved answers.
    own = {"enabled": True, "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False, "failIfUnavailable": True, "filesystem": {"denyRead": ["~/.config/superevolve"]}}
    settings = {"sandbox": {"enabled": False} if confined else own,
                "permissions": {"deny": ["Read(~/.config/superevolve/**)"]}}
    return [program, "-p", "--output-format", "stream-json", "--verbose", "--no-session-persistence", "--permission-mode", "acceptEdits", "--settings", json.dumps(settings),
            *(["--allowedTools", "Bash"] if confined else []), *(["--model", model] if model else [])]


def _workbuddy_command(program: str, model: str | None, last: Path, old: bool, confined: bool) -> list[str]:
    """The app keeps its command line as a script, and a Node.js to run it with. It takes the settings of a sandbox and
    does not keep to them (5.13.2): se gives it one."""
    return [*(["node"] if program.endswith(".mjs") else []), *_claude_command(program, model, last, old, True)]


def _claude_read(printed: str, last: Path) -> Said:
    said = Said(error=_("it ended without an answer"))
    for one in _lines(printed):
        if one.get("type") == "system" and one.get("subtype") == "init":
            said.model = str(one.get("model") or "").removeprefix("custom-local:")
        if one.get("type") == "result":
            text = str(one.get("result") or " ".join(str(told) for told in one.get("errors") or []))
            said.reply, said.error = ("", text or str(one.get("subtype"))) if one.get("is_error") or one.get("subtype") != "success" else (text, "")
    return said


def _codex_command(program: str, model: str | None, last: Path, old: bool, confined: bool) -> list[str]:
    # A profile keeps commands from the saved answers. Codex passes over it where its config sets the older sandbox (developers.openai.com/codex/permissions).
    kept = ["-s", "workspace-write"] if old else ["-c", 'default_permissions="se-run"', "-c", 'permissions.se-run={extends=":workspace",filesystem={"~/.config/superevolve"="deny"}}']
    if confined:
        kept = ["-s", "danger-full-access"]  # Of what the sandbox around se lets through.
    return [program, "exec", "--json", "--ephemeral", "--skip-git-repo-check", *kept, "-o", str(last), *(["-m", model] if model else []), "-"]


def _old_sandbox(home: Path, environ: Mapping[str, str]) -> bool:
    try:
        config = tomllib.loads((Path(environ.get("CODEX_HOME") or home / ".codex") / "config.toml").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return "sandbox_mode" in config or "profile" in config


def _codex_home(home: Path, environ: Mapping[str, str], work: Path) -> dict[str, str]:
    """Codex keeps its state in its home and does not start where it cannot: in another agent's sandbox. It gets a home
    in `work` then, whose entries are links to the real ones (its sign-in and config are read, not copied) but for that state."""
    real = Path(environ.get("CODEX_HOME") or home / ".codex")
    if not real.is_dir():
        return {}
    try:
        with tempfile.TemporaryFile(dir=real):
            return {}
    except OSError:
        own = work / ".codex-home"
        own.mkdir()
        for one in real.iterdir():
            if one.name in ("auth.json", "config.toml", "AGENTS.md", "skills", "plugins", "prompts", "rules", "models_cache.json"):
                (own / one.name).symlink_to(one)
        return {"CODEX_HOME": str(own)}


def _saw(printed: str, home: Path) -> bool:
    """Whether a session came upon the saved tables: their directory, or the name of a file in it."""
    return any(saved in printed or (home / saved).is_dir() and any(len(one.stem) >= 32 and one.stem in printed for one in (home / saved).iterdir()) for saved in SAVED)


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


def _opencode_command(program: str, model: str | None, last: Path, old: bool, confined: bool) -> list[str]:
    return [program, "run", "--format", "json", *(["-m", model] if model else [])]


def _opencode_read(printed: str, last: Path) -> Said:
    said, message = Said(error=_("it ended without an answer")), None
    for one in _lines(printed):
        part = one.get("part") or {}
        if one.get("type") == "error":
            told = one.get("error") or {}
            return Said(error=str((told.get("data") or {}).get("message") or told.get("name") or said.error))
        if one.get("type") == "text":  # The last message is the answer; those before go with what it was doing.
            said.reply = (said.reply + "\n\n" if part.get("messageID") == message else "") + str(part.get("text") or "")
            message, said.error = part.get("messageID"), ""
    return said


WORKBUDDY = "/Applications/WorkBuddy.app/Contents/Resources/app.asar.unpacked/cli/dist/codebuddy-lite-wb.mjs"


def _workbuddy_lent(url: str, token: str, model: str, place: Path) -> dict[str, str | None]:
    """A directory of its own for its settings: the app opens its sign-in to what it starts itself only."""
    offered = {"id": model, "name": model, "vendor": "SuperEvolve", "url": url + CHAT, "apiKey": token, "maxInputTokens": 200_000, "maxOutputTokens": 32_000, "supportsToolCall": True}
    (place / "models.json").write_text(json.dumps({"models": [offered], "availableModels": [model]}), encoding="utf-8")
    return {"WORKBUDDY_CONFIG_DIR": str(place), "CODEBUDDY_CONFIG_DIR": str(place)}


def _opened(printed: str) -> bool:
    """Whether a session that was told in words to use its skill read it: OpenCode and WorkBuddy have a tool for that, and a model may pass over it."""
    asked = set()
    for one in _lines(printed):
        part = one.get("part") or {}
        if part.get("tool") == "skill" and (part.get("state") or {}).get("status") == "completed":
            return True
        content = (one.get("message") or {}).get("content")
        for block in content if isinstance(content, list) else []:
            if block.get("type") == "tool_use" and block.get("name") == "Skill":
                asked.add(block.get("id"))
            if block.get("type") == "tool_result" and block.get("tool_use_id") in asked and not block.get("is_error") and "Can not find skill" not in json.dumps(block):
                return True
    return False


def _agent(kind: str) -> Agent:
    return next(one for one in AGENTS if one.kind == kind)


LAUNCHERS: dict[str, Launcher] = {
    "claude-code": Launcher(_agent("claude-code"), ("claude",), ".claude/skills", lambda name: f"/{name} ", _claude_command, _claude_read, True),
    "codex": Launcher(_agent("codex"), ("codex", "/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex"), ".agents/skills",
                      lambda name: f"${name} ", _codex_command, _codex_read, False),
    # The command line inside the app (5.13.2). The app opens its sign-in to what it starts itself only, so this one answers
    # with a model of the platform, in a directory of its own for its settings, and reads no skill but the one it is given.
    "workbuddy": Launcher(replace(_agent("workbuddy"), user_dirs=()), (WORKBUDDY,), ".codebuddy/skills", lambda name: f"Use the {name} skill.\n\n", _workbuddy_command, _claude_read, False, (), lent=_workbuddy_lent, borrows=True),
    # opencode.ai/docs/skills and /docs/permissions, 1.19.6. It is not among the agents `se agent connect` reports.
    "opencode": Launcher(Agent("opencode", "OpenCode", (), ("opencode",), (), (".config/opencode/skills", ".agents/skills", ".claude/skills"), (".opencode/skills", ".agents/skills", ".claude/skills")),
                         ("opencode",), ".agents/skills", lambda name: f"Use the {name} skill.\n\n", _opencode_command, _opencode_read, False,
                         (".local/share/opencode", ".local/state/opencode", ".cache/opencode", ".config/opencode"),
                         settings=(("OPENCODE_CONFIG_CONTENT", '{"permission":{"*":"allow","external_directory":"allow","question":"deny"}}'),)),
}
CUSTOM = "custom"
TOLD = ("opencode", "workbuddy")  # They are told of their skill in words, may pass over it, and say whether they read it.


def _custom_lent(url: str, token: str, model: str, place: Path) -> dict[str, str | None]:
    """The variables most programs take the address and key of a model from."""
    return {"OPENAI_BASE_URL": url + "/v1", "OPENAI_API_KEY": token, "ANTHROPIC_BASE_URL": url, "ANTHROPIC_API_KEY": token, "ANTHROPIC_AUTH_TOKEN": token}


def custom(command: str, cwd: Path, states: list[str], home: Path) -> Launcher:
    """Any program that reads a question from its standard input and prints the answer. It is started in a directory of
    its own, so a file of here that the command names is given by its whole path."""
    try:
        words = shlex.split(command)
    except ValueError as error:
        raise invalid_input(_("--command cannot be read: {error}").format(error=error)) from error
    if not words:
        raise invalid_input(_("--command is empty"))
    here = [(cwd / Path(one).expanduser()) for one in words]
    files = [path.is_file() for path in here]
    words = [str(path.resolve()) if there else one for one, path, there in zip(words, here, files, strict=True)]
    label = next((path.name for path, there in reversed(list(zip(here, files, strict=True))) if there), Path(words[0]).name)
    kept = []
    for one in states:
        place = (home / Path(one).expanduser()).resolve()
        if place == home.resolve() or not place.is_relative_to(home.resolve()) or (home / SAVED[0]).parent.resolve().is_relative_to(place) or place.is_relative_to((home / SAVED[0]).parent.resolve()):
            raise invalid_input(_("--state-dir is a directory inside your home directory, and not one that holds the saved tables: {place}").format(place=one))
        kept.append(str(place.relative_to(home.resolve())))
    return Launcher(Agent(CUSTOM, label, (), (), (), (), ()), (words[0],), ".agents/skills", lambda name: f"Use the {name} skill: read .agents/skills/{name}/SKILL.md first.\n\n",
                    lambda program, model, last, old, confined: [program, *(one.replace("{model}", model or "") for one in words[1:])],
                    lambda printed, last: Said(reply=printed), False, tuple(kept), lent=_custom_lent)


SEATBELT = "/usr/bin/sandbox-exec"


async def _confined(work: Path, home: Path, environ: Mapping[str, str]) -> bool:
    """Whether se runs in the sandbox of another agent. macOS starts no sandbox inside another, and that one holds for
    all that se starts: an agent's own is left off then. Only where it keeps the home directory from being written."""
    if sys.platform != "darwin" or os.access(home, os.W_OK):
        return False
    code, _out, _err = await _run([SEATBELT, "-p", "(version 1)(allow default)", "/usr/bin/true"], work, environ, "", 20)
    return code != 0


def _opencode_home(home: Path, environ: Mapping[str, str], work: Path) -> dict[str, str]:
    """Places for OpenCode's state where its own cannot be written, with its sign-in linked."""
    places = {name: work / f".opencode-{name.lower()}" for name in ("DATA", "STATE", "CACHE")}
    for place in places.values():
        (place / "opencode").mkdir(parents=True)
    signed = Path(environ.get("XDG_DATA_HOME") or home / ".local/share") / "opencode/auth.json"
    if signed.is_file():
        (places["DATA"] / "opencode/auth.json").symlink_to(signed)
    return {f"XDG_{name}_HOME": str(place) for name, place in places.items()}


async def _boxed(launcher: Launcher, name: str, work: Path, home: Path, environ: Mapping[str, str]) -> list[str]:
    """What to start an agent without a sandbox of its own with: it writes to its session and its state only, and cannot read the saved answers."""
    if launcher.writes is None:
        return []
    refused = CliError("agent_unsafe", _("{agent} has no sandbox of its own, and se can give it one on macOS only.").format(agent=name), 2)
    if sys.platform != "darwin":
        raise refused
    places = [work, Path("/private/var/folders"), Path("/private/tmp"), Path("/dev"), *(home / one for one in launcher.writes)]
    rules = "".join(f"(subpath {json.dumps(str(one.resolve()), ensure_ascii=False)})" for one in places)
    kept = json.dumps(str((home / SAVED[0]).parent.resolve()), ensure_ascii=False)
    profile = f"(version 1)(allow default)(deny file-write*)(allow file-write* {rules})(deny file-read* file-write* (subpath {kept}))"
    code, _out, _err = await _run([SEATBELT, "-p", profile, "/usr/bin/true"], work, environ, "", 20)
    if code:
        raise refused
    return [SEATBELT, "-p", profile]


def child_environment(environ: Mapping[str, str]) -> dict[str, str]:
    return {key: value for key, value in environ.items() if not key.startswith(SESSION) or key.startswith(KEPT)}


async def _run(command: list[str], where: Path, environ: Mapping[str, str], prompt: str, patience: float) -> tuple[int, str, str]:
    # OpenCode takes PWD for the directory it is in, and would work where se was called.
    process = await asyncio.create_subprocess_exec(*command, cwd=where, env={**environ, "PWD": str(where)}, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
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


async def program_of(launcher: Launcher, where: Path, environ: Mapping[str, str]) -> str:
    """The program to start: the one its variable names, else the newest there is. An app updates its own and leaves an older one on PATH."""
    variable = f"SE_{launcher.reads.kind.upper().replace('-', '_')}_PROGRAM"
    if named := environ.get(variable):
        if found := shutil.which(named, path=environ.get("PATH")):
            return found
        raise invalid_input(_("{variable} names no program: {program}").format(variable=variable, program=named))
    found = [path for one in launcher.programs if (path := one if one.endswith(".mjs") and Path(one).is_file() else shutil.which(one, path=environ.get("PATH")))]
    if not found:
        raise CliError("agent_missing", _("The command line of {agent} is not on this computer. Install it and sign in, then run this again.").format(agent=launcher.reads.label), 2)
    if len(found) == 1:
        return found[0]
    ages = [await _version(path, where, environ) for path in found]
    return found[ages.index(max(ages))]


def _text(folder: Path) -> bytes:
    try:
        return (folder / "SKILL.md").read_bytes()
    except OSError:
        return b""


def skill_of(launcher: Launcher, given: str, cwd: Path, home: Path, environ: Mapping[str, str], whole: bool = False) -> tuple[str, str, Path | None]:
    """A skill by its directory or its name: what to call it, what to show of it, and the directory to give a session,
    None when the agent reads it by itself already. whole: the directory in any case, for a session that is not here."""
    agents = [launcher.reads, *(one for one in AGENTS if one is not launcher.reads)]
    own = _skills(agents[0], home, None, environ)
    folder = (cwd / Path(given).expanduser()).resolve()
    if (folder / "SKILL.md").is_file():
        skill = read_skill(folder) or {}
        name = skill.get("name") or folder.name
    else:
        name = given
        if name in own:
            return name.rpartition(":")[2] if whole else name, _shown(name, own[name][0]), own[name][0] if whole else None
        found = next((places[name] for agent in agents if name in (places := _skills(agent, home, cwd, environ))), None)
        if not found:
            raise invalid_input(_("No such skill on this computer: {name}. Give its name, or the directory of its SKILL.md.").format(name=given))
        folder, name = found[0], name.rpartition(":")[2]
    if not re.fullmatch(r"[\w.-]+", name) or name.startswith("."):
        raise invalid_input(_("A skill's name has only letters, digits, dots and hyphens: {name}").format(name=name))
    if name in own and not whole:
        if _text(own[name][0]) != _text(folder):
            raise invalid_input(_("{agent} has another skill named {name} installed, and would read that one. Rename one of them.").format(agent=launcher.reads.label, name=name))
        return name, _shown(name, folder), None
    return name, _shown(name, folder), folder


NOT_GIVEN = shutil.ignore_patterns(".*", "se-environment.json", "Dockerfile", "docker-compose*")  # They say where a question runs, not what it is about.


def _shown(name: str, folder: Path) -> str:
    version = frontmatter(_text(folder).decode("utf-8", "replace")).get("version", "").strip()
    return f"{name} {version}" if version else name


def _left(where: Path, said: Said, had: Mapping[str, bytes]) -> None:
    """The files the session left, but hidden ones (among those is the skill it was given) and what it was given as it was."""
    for path in sorted(where.rglob("*")):
        inside = path.relative_to(where)
        if path.is_file() and not path.is_symlink() and not any(part.startswith(".") for part in inside.parts) and had.get(inside.as_posix()) != _digest(path):
            said.files.append({"path": str(path), "name": inside.as_posix()})


def _only(said: Said, names: list[str]) -> None:
    """Of what a session came to, what the question asks for: these files, or the reply when it names none."""
    found = [next((one for one in said.files if one["name"] == name), None) or next((one for one in said.files if one["name"].endswith("/" + name)), None) for name in names]
    said.files = [one for one in found if one]
    if missing := [name for name, one in zip(names, found, strict=True) if not one]:
        said.error = _("it did not hand in {files}").format(files=_(", ").join(missing))


def _digest(path: Path) -> bytes:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").digest()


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


async def answer(launcher: Launcher, questions: list[dict[str, str]], work: Path, *, home: Path, cwd: Path, environ: Mapping[str, str], skill: str | None, model: str | None,
                 paired: bool, tell: Callable[[str], None], patience: float = PATIENCE, models: tuple[str, str] | None = None,
                 at_once: int = AT_ONCE, materials: Mapping[str, Path] | None = None, hands_in: Mapping[str, list[str]] | None = None) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """The answers as `se table show` takes them, and why each question without one has none. `models`: where the platform
    takes model calls and the key for them, for a model of its own. `hands_in`: the files each question asks for, none for a reply."""
    given = {"home": home, "cwd": cwd, "environ": environ, "skill": skill, "model": model, "paired": paired, "tell": tell, "patience": patience, "at_once": at_once, "materials": materials or {}, "hands_in": hands_in or {}}
    if not models or not launcher.lent:
        return await _answer(launcher, questions, work, **given, own={})
    if not model:
        raise invalid_input(_("Name a model of the platform with --model: se models lists them"))
    # Which way a program of the person's own calls is not known here.
    if launcher.reads.kind != CUSTOM and (why := await asyncio.to_thread(refused, *models, model, launcher.speaks)):
        raise CliError("model_unavailable", _("{model} does not take calls from {agent} now: {reason}. Name another model with --model, or use another agent.").format(model=model, agent=launcher.reads.label, reason=why.rstrip(".")), 5)
    with lent(*models, model) as (url, token):
        place = work / ".lent"
        place.mkdir()
        without = ",".join(filter(None, [environ.get("NO_PROXY") or environ.get("no_proxy"), "127.0.0.1"]))
        return await _answer(launcher, questions, work, **given, own={**launcher.lent(url, token, model, place), "NO_PROXY": without, "no_proxy": without})


async def _answer(launcher: Launcher, questions: list[dict[str, str]], work: Path, *, home: Path, cwd: Path, environ: Mapping[str, str], skill: str | None, model: str | None,
                  paired: bool, tell: Callable[[str], None], patience: float, at_once: int, materials: Mapping[str, Path], hands_in: Mapping[str, list[str]], own: dict[str, str | None]) -> tuple[dict[str, Any], list[dict[str, str]]]:
    kind, clean = launcher.reads.kind, child_environment(environ)
    if not model and not launcher.tells_model:
        raise invalid_input(_("{agent} does not say which model it uses: give one with --model").format(agent=launcher.reads.label))
    program = await program_of(launcher, work, environ)
    name, shown, folder = skill_of(launcher, skill, cwd, home, environ) if skill else ("", "", None)
    old = _old_sandbox(home, environ)
    if kind == "codex":
        clean |= _codex_home(home, environ, work)
    clean |= dict(launcher.settings)
    clean = {key: value for key, value in {**clean, **own}.items() if value is not None}
    if program.endswith(".mjs"):
        nodes = sorted(home.glob(".workbuddy/binaries/node/platforms/*/versions/*/bin"))
        clean["PATH"] = os.pathsep.join([*map(str, nodes[-1:]), clean.get("PATH", "")])
    confined = await _confined(work, home, clean)
    if confined and kind == "opencode":
        clean |= _opencode_home(home, environ, work)
    box = [] if confined else await _boxed(launcher, launcher.reads.label, work, home, clean)
    turn, finished, nested = asyncio.Semaphore(at_once), 0, False

    async def one(number: int, question: dict[str, str]) -> Said:
        nonlocal finished, nested
        where, last = work / str(number), work / f"{number}.last"
        where.mkdir()
        if folder:
            shutil.copytree(folder, where / launcher.skills / name)
        had = {}
        if question["case"] in materials:  # What the question comes with, where the session looks for it.
            shutil.copytree(materials[question["case"]], where, dirs_exist_ok=True, ignore=NOT_GIVEN)
            had = {path.relative_to(where).as_posix(): _digest(path) for path in where.rglob("*") if path.is_file()}
        async with turn:
            try:
                code, out, err = await _run([*box, *launcher.command(program, model, last, old, confined) ], where, clean, f"{launcher.call(name)}{question['task']}" if name else question["task"], patience)
                said = launcher.read(out, last)
                if code and not said.error:
                    said.error = _("it ended with {code}").format(code=code)
                if said.error and not _lines(out) and err.strip():
                    said.error = err.strip().splitlines()[-1]
                if name and not said.error and kind in TOLD and not _opened(out):
                    said = Said(error=_("it did not read the skill {name}").format(name=name))
                if "sandbox_apply: Operation not permitted" in out:  # Not what the skill or the model can do: no command ran.
                    nested = True
                    said = Said(error=_("its commands were not permitted to run: {agent} was started inside the sandbox of another agent").format(agent=launcher.reads.label))
                if _saw(out, home) and not any(saved in question["task"] for saved in SAVED):  # Not every agent's sandbox keeps a session from reading them.
                    said = Said(error=_("it looked into the saved tables, where the answers are"))
            except TimeoutError:
                said = Said(error=_("it took longer than {minutes} minutes").format(minutes=round(patience / 60)))
            except OSError as error:
                said = Said(error=str(error))
        if not said.error:
            _left(where, said, had)
            if (names := hands_in.get(question["case"])) is not None:
                _only(said, names)
            if len(said.files) > FILES:
                said.error = _("it left {count} files, more than the {most} a cell takes").format(count=len(said.files), most=FILES)
            if not said.reply.strip() and not said.files:
                said.error = _("it ended without an answer")
        finished += 1
        tell(f"{finished}/{len(questions)} {question['case']}{': ' + said.error if said.error else ''}")
        return said

    if sys.platform != "win32" and (whole := asyncio.current_task()):  # An agent that gives up on se ends it with this; the sessions end with it.
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, whole.cancel)
    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(one(number, question)) for number, question in enumerate(questions, 1)]
    told = [(question["case"], task.result()) for question, task in zip(questions, tasks, strict=True)]
    failed = [{"case": case, "reason": said.error[:500]} for case, said in told if said.error]
    if len(failed) == len(told):
        message = _("{agent} answered no question: {reason}").format(agent=launcher.reads.label, reason=failed[0]["reason"])
        if "uthentication required" in failed[0]["reason"] or "ot logged in" in failed[0]["reason"]:
            message = _("Sign in to {agent} on this computer first, then run this again.").format(agent=launcher.reads.label)
        if nested or "not permitted" in failed[0]["reason"]:
            message += " " + _("The sandbox of the agent that ran se does not let it start another one: have this command approved to run outside the sandbox.")
        raise CliError("agent_failed", message, 5, extra={"failed": failed})
    used = sorted({said.model for _case, said in told if said.model and not said.error})
    if len(used) > 1:
        raise CliError("agent_failed", _("The questions were answered by different models: {models}").format(models=", ".join(used)), 5)
    version = ".".join(map(str, await _version(program, work, clean))) if kind != CUSTOM and not program.endswith(".mjs") else ""
    run = {"id": f"{kind}-{datetime.now(UTC):%Y%m%dT%H%M%S%f}", "model": model_name(used[0] if used else model or ""), "harness": launcher.reads.label, "prompt": (_("{skill} (use not confirmed)").format(skill=shown) if kind == CUSTOM else shown) or _("no skill"), **({"version": version} if version else {})}
    answers = [{"case": case, **(_pair(said.reply) if paired else {"reply": said.reply.strip()}), **({"files": said.files} if said.files else {})} for case, said in told if not said.error]
    return {"run": run, "answers": answers}, failed

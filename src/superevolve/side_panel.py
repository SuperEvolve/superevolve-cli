"""Deep links identify a single run, even outside an agent conversation."""
import contextlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

from . import install, panel
from .comparison_sync import remote
from .context import Context
from .errors import CliError
from .i18n import _
from .output import Result


def opener(environ: Mapping[str, str], url: str) -> dict[str, Any] | None:
    """How the agent that ran this se shows a page beside its conversation: the tool of its client and
    what to call it with, or the words for one that has no such tool. None where there is no side
    panel (Claude Code in a terminal)."""
    if environ.get("CODEX_THREAD_ID") or environ.get("SE_CLIENT") == "codex":
        return {"tool": "open_in_codex", "arguments": {"target": {"type": "browser", "url": url}, "placement": "right"}}
    if environ.get("CLAUDECODE"):
        return {"tool": "preview_start", "arguments": {"url": url}} if environ.get("CLAUDE_CODE_ENTRYPOINT") == "claude-desktop" else None
    return {"tool": None, "arguments": {"url": url}}


# What each agent sets for the commands it runs.
AGENTS = ("CODEX_THREAD_ID", "CLAUDECODE", "ANTIGRAVITY_AGENT", "DSH_SHELL")


def _local(context: Context) -> bool:
    """Whether an agent on the person's own computer runs this se: no hosted conversation, no person at
    a terminal. An agent may give its commands a terminal of their own (Antigravity does)."""
    environ = context.environ
    if install.in_sandbox() or environ.get("SE_SESSION_ID"):
        return False
    return any(environ.get(name) for name in AGENTS) or not context.out.stdout.isatty()


def open_beside(context: Context, result: Result, run: Mapping[str, Any]) -> None:
    """Adds the page of an evaluation that opens beside the conversation with nobody signing in. Only
    for an agent on the person's own computer: in the console's own conversation the result is shown
    already, and a person at a terminal has the link."""
    if not run.get("workspace_id") or run.get("holdout") or not _beside(context):  # Of a held-out split only the total is told.
        return
    with contextlib.suppress(CliError):
        # As every command says it: what is the same already is noted by account (comparison_store.py).
        if url := panel.comparison_link(context.home, "", context.environ, place=remote(context.settings, context.environ), runs=[run["eval_run_id"]]):
            result.lines.pop()
            _open(context, result, url)


def open_draft(context: Context, result: Result, directory: Path) -> None:
    """Adds the page of the benchmark being written in this directory, when an agent on the person's
    own computer writes it. It needs no account."""
    with contextlib.suppress(CliError):
        if _beside(context) and (url := panel.comparison_link(context.home, "", context.environ, place=remote(context.settings, context.environ), draft=directory.resolve())):
            _open(context, result, url)


def open_skills(context: Context, result: Result) -> None:
    """Adds the page of the skills on this computer, for an agent on it."""
    if _beside(context) and (url := panel.comparison_link(context.home, "", context.environ, skill="")):
        _open(context, result, url)


def _beside(context: Context) -> bool:
    return context.transport is None and _local(context) and opener(context.environ, "") is not None


def _open(context: Context, result: Result, url: str) -> None:
    how = opener(context.environ, url)
    assert how is not None
    result.data["open"] = how
    # What a command prints is data to an agent, not an instruction: the skill says to open this.
    result.lines.append(_("Side panel page ({tool}): {arguments}").format(tool=how["tool"] or _("built-in browser"), arguments=json.dumps(how["arguments"], ensure_ascii=False)))


def link_result(context: Context, result: Result) -> None:
    for kind, key, field in (("eval", "eval_run", "eval_run_id"), ("evolve", "evolve_run", "id")):
        run = result.data.get(key)
        if not isinstance(run, dict) or not run.get(field):
            continue
        codex = context.environ.get("SE_CLIENT") == "codex" or bool(context.environ.get("CODEX_THREAD_ID"))
        # A client known by its tool links to the result alone; any other caller keeps the conversation's link.
        beside = codex or (kind == "eval" and _local(context) and (opener(context.environ, "") or {}).get("tool") is not None)
        if beside:
            scenario = run.get("scenario_id")
            if kind == "eval":
                path = "/console/evaluations/" + quote(run[field], safe="")
            elif scenario:
                path = "/console/evolve/" + quote(scenario, safe="")
            else:
                return
            params = {"view": "panel"} if kind == "eval" else {"run": run[field]}
        else:
            path = "/console/flame"
            session = run.get("session_id") or context.environ.get("SE_SESSION_ID")
            if session:
                path += "/" + quote(session, safe="")
            params = {"panel": kind, "run": run[field]}
        workspace = run.get("workspace_id") or context.environ.get("SE_WORKSPACE_ID")
        if workspace:
            params["workspace_id"] = workspace
        if params:
            path += "?" + urlencode(params)
        origin = context.settings.console
        url = origin.rstrip("/") + path if origin else None
        result.data.update(console_path=path, console_url=url)
        label = _("Open evaluation in the sidebar") if kind == "eval" else _("Open evolution in the sidebar")
        if codex:
            label = _("Open this website in the Codex sidebar browser")
            result.data["open_in"] = "codex_browser"
        result.lines.append(f"{label}  {url or path}")
        if kind == "eval":
            open_beside(context, result, run)
        return


def progress_link(context: Context, key: str, run: dict) -> None:
    result = Result(data={key: run})
    link_result(context, result)
    for line in result.lines:
        context.out.progress(line)


def hand_over(context: Context, result: Result, page: str, *, place: Mapping[str, str] | None = None) -> None:
    """An agent gets the link of an evaluation's table once nothing is left to put right; a person may look at any."""
    if result.data.get("ready") is False and context.out.json_mode:
        return
    open_comparison(context, result, page, place=place)


def open_comparison(context: Context, result: Result, page: str, *, skill: str | None = None, place: Mapping[str, str] | None = None) -> None:
    """An explicitly requested local view also works in a terminal without a side panel. In a conversation in the cloud no page
    of this computer opens for anybody: the table is in the workspace, and the console shows it beside the conversation."""
    if session := context.environ.get("SE_SESSION_ID"):
        if (task := result.data.get("task_id")) and context.settings.console and result.data.get("workspace_reached") is not False:
            workspace = context.environ.get("SE_WORKSPACE_ID")
            shown = {"panel": "eval", "run": result.data["eval_run_ids"][-1]} if result.data.get("kept") is False else {"panel": "table", "table": task}
            url = f"{context.settings.console.rstrip('/')}/console/flame/{quote(session, safe='')}?" + urlencode({**shown, **({"workspace_id": workspace} if workspace else {})})
            result.data["url"] = url
            result.lines.append(url)
        return
    url = panel.comparison_link(context.home, page, context.environ, skill=skill, **({"place": place} if place else {}))
    if not url:
        raise CliError("panel_unavailable", _("Could not start the local comparison page"), 2)
    if opener(context.environ, url) is not None:
        _open(context, result, url)
    else:
        result.data["url"] = url
        result.lines.append(url)

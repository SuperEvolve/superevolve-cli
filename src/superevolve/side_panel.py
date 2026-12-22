"""Deep links identify a single run, even outside an agent conversation."""
from urllib.parse import quote, urlencode

from .context import Context
from .i18n import _
from .output import Result


def link_result(context: Context, result: Result) -> None:
    for kind, key, field in (("eval", "eval_run", "eval_run_id"), ("evolve", "evolve_run", "id")):
        run = result.data.get(key)
        if not isinstance(run, dict) or not run.get(field):
            continue
        codex = context.environ.get("SE_CLIENT") == "codex" or bool(context.environ.get("CODEX_THREAD_ID"))
        if codex:
            scenario = run.get("scenario_id")
            if kind == "eval":
                path = "/console/evaluations/" + quote(run[field], safe="")
            elif scenario:
                path = "/console/evolve/" + quote(scenario, safe="")
            else:
                return
            params = {} if kind == "eval" else {"run": run[field]}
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
        return


def progress_link(context: Context, key: str, run: dict) -> None:
    result = Result(data={key: run})
    link_result(context, result)
    for line in result.lines:
        context.out.progress(line)

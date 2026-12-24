"""se eval artifacts, se eval download: the files a run's trials left (not for a held-out split)."""

from __future__ import annotations

import argparse
import base64
from pathlib import Path, PurePosixPath

from superevolve_sdk import ApiError, Client, models

from .. import text
from ..context import Context
from ..errors import REFUSED, UNAVAILABLE, CliError
from ..i18n import _, ngettext
from ..output import Result, Table

_ARTIFACT = "/v1/eval-runs/{run_id}/trials/{trial_id}/artifacts/{path}"


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    from .coverage import coverage_command
    from .efficiency import efficiency_command
    coverage = subcommands.add_parser("coverage", parents=[common], help=_("check distinct tasks and capability gaps"))
    coverage.add_argument("run_id")
    coverage.add_argument("--plan", help=_("JSON file mapping capabilities to expected task IDs"))
    coverage.set_defaults(handler=coverage_command)
    efficiency = subcommands.add_parser("efficiency", parents=[common])  # no help: it scores benchmarks of se itself, so --help leaves it out
    efficiency.add_argument("run_id")
    efficiency.add_argument("--workflow", choices=["lookup", "preview-init"], default="lookup")
    efficiency.add_argument("--target-seconds", type=float, required=True)
    efficiency.set_defaults(handler=efficiency_command)
    artifacts = subcommands.add_parser("artifacts", parents=[common], help=_("list the files a trial left; with a path, print that file's content"))
    artifacts.add_argument("run_id")
    artifacts.add_argument("trial", help=_("a trial id, a trial name, or a task id (when the task ran only once)"))
    artifacts.add_argument("path", nargs="?", help=_("a file's path, such as agent/trajectory.json"))
    artifacts.set_defaults(handler=artifacts_command)
    download = subcommands.add_parser("download", parents=[common], help=_("download the files every trial left to this computer"))
    download.add_argument("run_id")
    download.add_argument("-o", "--output", help=_("the directory to download into; defaults to ./<run id>"))
    download.set_defaults(handler=download_command)


async def trials_of(client: Client, run_id: str) -> list[models.EvalTrial]:
    answer = await client.get("/v1/eval-runs/{run_id}/trials", path={"run_id": run_id}, model=models.ListEvalRunTrialsResponse200)
    return list(answer.trials)


def find_trial(trials: list[models.EvalTrial], wanted: str, run_id: str) -> models.EvalTrial:
    exact = [trial for trial in trials if wanted in (trial.trial_id, trial.trial)]
    if exact:
        return exact[0]
    of_task = [trial for trial in trials if trial.task == wanted]
    if len(of_task) == 1:
        return of_task[0]
    if of_task:
        message = _("task {task} ran {count} times in run {run}; give the trial id of one of them: {trials}").format(
            task=wanted, count=len(of_task), run=run_id, trials=_(", ").join(trial.trial_id for trial in of_task))
        raise CliError("trial_ambiguous", message, REFUSED)
    raise CliError("trial_not_found", _("run {run} has no trial or task {wanted} (se eval trials {run} lists them all)").format(run=run_id, wanted=wanted), REFUSED)


def safe_relative(path: str) -> PurePosixPath:
    """A file path the service lists, as a path inside the download directory, or an error."""
    relative = PurePosixPath(path)
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        raise CliError("invalid_answer", _("the service listed the file path {path}, which is outside the trial's directory; it was not downloaded").format(path=repr(path)),
                       UNAVAILABLE)
    return relative


async def read_file(client: Client, run_id: str, trial_id: str, path: str) -> bytes:
    """One file, read whole inside the request: a cut connection is tried again, then reported."""
    response = await client.send("GET", _ARTIFACT, path={"run_id": run_id, "trial_id": trial_id, "path": path}, headers={"accept": "*/*"})
    return response.content


async def artifacts_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        trial = find_trial(await trials_of(client, args.run_id), args.trial, args.run_id)
        if args.path is None:
            answer = await client.get("/v1/eval-runs/{run_id}/trials/{trial_id}/artifacts", path={"run_id": args.run_id, "trial_id": trial.trial_id},
                                      model=models.ListEvalTrialArtifactsResponse200)
            data = {"trial_id": trial.trial_id, "task": trial.task, **answer.to_dict()}
            if not answer.files:
                return Result(data=data, lines=[_("This trial left no files")], brief="0")
            table = Table(headers=[_("Size"), _("Path")], rows=[[text.size(item.size), item.path] for item in answer.files], right=frozenset({0}))
            return Result(data=data, table=table, brief=str(len(answer.files)))
        content = await read_file(client, args.run_id, trial.trial_id, args.path)
    try:
        data = {"trial_id": trial.trial_id, "path": args.path, "size": len(content), "encoding": "utf-8", "content": content.decode("utf-8")}
    except UnicodeDecodeError:
        data = {"trial_id": trial.trial_id, "path": args.path, "size": len(content), "encoding": "base64", "content": base64.b64encode(content).decode()}
    return Result(data=data, raw=content)


async def download_command(context: Context, args: argparse.Namespace) -> Result:
    out = context.path(args.output or args.run_id)
    written = 0
    total = 0
    skipped: list[dict[str, str]] = []
    async with context.client() as client:
        for trial in await trials_of(client, args.run_id):
            if not trial.artifacts_readable or trial.artifacts_error:
                reason = trial.artifacts_error or _("files not saved yet ({state})").format(state=trial.state)
                skipped.append({"trial_id": trial.trial_id, "task": trial.task, "reason": reason})
                if not trial.artifacts_readable:
                    continue
            try:
                listing = await client.get("/v1/eval-runs/{run_id}/trials/{trial_id}/artifacts", path={"run_id": args.run_id, "trial_id": trial.trial_id},
                                           model=models.ListEvalTrialArtifactsResponse200)
            except ApiError as error:
                if error.code not in ("trial_not_found", "artifacts_not_ready"):
                    raise
                skipped.append({"trial_id": trial.trial_id, "task": trial.task, "reason": _("{message} ({code})").format(message=error.message, code=error.code)})
                continue
            for item in listing.files:
                target = out / Path(*safe_relative(trial.trial).parts) / Path(*safe_relative(item.path).parts)
                content = await read_file(client, args.run_id, trial.trial_id, item.path)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
                written += 1
                total += len(content)
            context.out.progress(ngettext("{trial}: {count} file", "{trial}: {count} files", len(listing.files)).format(trial=trial.trial, count=len(listing.files)))
    lines = [ngettext("Downloaded {count} file ({size}) to {path}", "Downloaded {count} files ({size}) to {path}", written).format(
        count=written, size=text.size(total), path=out)]
    lines.extend(_("  skipped {trial} ({task}): {reason}").format(trial=item["trial_id"], task=item["task"], reason=item["reason"]) for item in skipped)
    return Result(data={"out": str(out), "files": written, "bytes": total, "skipped": skipped}, lines=lines, brief=str(out))

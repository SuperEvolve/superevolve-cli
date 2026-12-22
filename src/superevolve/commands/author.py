"""se benchmark author: delegate asynchronous authoring and quality evolution to AutoBench.

AutoBench produces verified task drafts and never publishes benchmarks directly.
Pull exported tasks with `se benchmark author pull` and publish with `se benchmark push --version <ver>`.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import tempfile
from pathlib import Path
from typing import Any

from superevolve_sdk import (
    ApiConnectionError,
    ApiError,
    Client,
    download_draft_task,
    models,
)
from superevolve_sdk.waiting import read_until

from ..context import Context, chunks, write_whole
from ..errors import (
    FAILED,
    INTEGRITY,
    REFUSED,
    UNAVAILABLE,
    USAGE,
    CliError,
    invalid_input,
    unanswered,
    usage,
    while_waiting,
)
from ..i18n import _, ngettext, task_locale
from ..output import Result, Table
from . import positive
from .benchmark_policy import language_flag, purpose_flag, select_split, task_language
from .datasets import _options, _unpack
from .delegate import delivery

_JOB = re.compile(r"job-[0-9a-f]{32}")
# A watch stops where a person is needed or the job has ended.
SETTLED = ("input_required", "ready", "cancelled", "failed")
ENDED_BADLY = ("cancelled", "failed")
_TASK = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
_DIGEST = re.compile(r"[0-9a-f]{64}")


def _rounds(value: str) -> int:
    """How many author -> assess rounds the quality loop runs: 0 to 10, autobench's own bounds."""
    try:
        parsed = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(_("{value} is not a whole number").format(value=value)) from None
    if not 0 <= parsed <= 10:
        raise argparse.ArgumentTypeError(_("{value} must be between 0 and 10").format(value=value))
    return parsed


def register(benchmark: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    """se benchmark author: asynchronous authoring jobs in the cloud."""
    actions = benchmark.add_parser("author", parents=[common], help=_(
        "author a benchmark in the cloud with AutoBench: start a job, send answers/feedback, pull finished tasks, then publish via se benchmark push")).add_subparsers(
        dest="author_action", metavar=_("<action>"), required=True)

    def action(name: str, handler: Any, help_text: str, *, job: bool = True) -> argparse.ArgumentParser:
        parser = actions.add_parser(name, parents=[common], help=help_text)
        if job:
            parser.add_argument("job_id")
        parser.set_defaults(handler=handler)
        return parser

    start = action("start", start_command, _("hand a new authoring job to AutoBench"), job=False)
    start.add_argument("--dry-run", action="store_true", help=_("preview task language and split policy without creating a job"))
    start.add_argument("--sample-dir", help=_("initialize a local example in the preview language (requires --dry-run)"))
    language_flag(start)
    purpose_flag(start)
    start.add_argument("--title", required=True)
    start.add_argument("--driver", required=True, help=_("the ACP driver that writes the tasks, as declared in the sandbox"))
    start.add_argument("--model", help=_("the model that writes the tasks; defaults to the default model in the platform's model catalog"))
    start.add_argument("-o", "--output", help=_("save the dry-run JSON preview to a file"))
    source = start.add_mutually_exclusive_group()
    source.add_argument("--requirements-file", dest="requirements", type=lambda path: "@" + path,
                        help=_("read requirements from a file"))
    source.add_argument("--requirements", help=_("the requirements, as text or @<file path>; may be left out when you give only materials"))
    start.add_argument("--name", help=_("the target benchmark name; defaults to the job id"))
    start.add_argument("--base-version", type=positive, help=_("the version of an existing benchmark to build on; needs --name"))
    start.add_argument("--count", type=positive, default=8)
    start.add_argument("--target-driver", help=_("the driver of the agent these tasks will evaluate; give it with --target-model"))
    start.add_argument("--target-model", help=_("the target agent's model"))
    start.add_argument("--target-agent", help=_("optional: the workspace agent the tasks will evaluate, as NAME or NAME@vN"))
    start.add_argument("--quality-rounds", type=_rounds, help=_(
        "the most rounds the quality loop runs (author → four checks → send back for changes); default 5, 0 turns it off; "
        "trial runs and rework use credits"))
    start.add_argument("--max-target-score", type=float, help=_("the highest mean score the target agent may get over all tasks (0–1); default 0.8"))
    start.add_argument("--no-verify", action="store_true", help=_("don't verify the tasks automatically for now"))
    start.add_argument("--description")
    start.add_argument("--runtime", help=_("optional: the benchmark's default sandbox runtime (names in se runtimes); put the tasks' environment versions in the requirements"))
    start.add_argument("--auto-split", metavar="SPLIT=RATIO,...")
    start.add_argument("--stratify", metavar="FIELD,...")
    start.add_argument("--seed", type=int)
    start.add_argument("--wait", action="store_true", help=_(
        "wait until the job needs you (a question to answer) or ends; by default, return once it is started"))
    status = action("status", status_command, _("show the job's progress, passed/reworking tasks, and what it needs from you"))
    status.add_argument("--watch", action="store_true", help=_("keep refreshing until the job needs you or ends; exits 1 when it fails or is cancelled"))
    action("list", list_command, _("list the authoring jobs in your account"), job=False)
    comments = action("comments", comments_command, _("list the job's comments, with the authoring agent's reply to each comment a person wrote"))
    comments.add_argument("--task", dest="task_id", help=_("only this task's comments"))
    comments.add_argument("--open", action="store_true", help=_("only the comments not yet resolved"))
    action("tasks", tasks_command, _("list the tasks and their check results")).add_argument("--ready-only", action="store_true")
    show = action("show", show_command, _("preview one task's text"))
    show.add_argument("task_id")
    show.add_argument("--include-solution", action="store_true", help=_("also show the reference solution and the grading scripts"))
    send = action("send", message_command, _("send a reply to clarifying questions or feedback on the draft/task"))
    send.add_argument("content")
    send.add_argument("--task", dest="task_id", help=_("target a specific task"))
    send.add_argument("--severity", choices=("info", "suggestion", "blocker"))
    send.add_argument("--immediate", action="store_true", help=_("trigger an immediate revision round"))
    for parser in (start, send):
        parser.add_argument("--file", dest="files", action="append", metavar="PATH")
        parser.add_argument("--message-id", help=_("reuse it to retry the same message, so nothing is created or commented twice"))
    pull = action("pull", pull_command, _("export draft task directories cleanly (ready to inspect or publish via se benchmark push --version)"))
    pull.add_argument("-o", "--output", help=_("the directory to put them in; defaults to the job id"))
    pull.add_argument("--task", dest="task_ids", action="append", help=_("only pull this task (repeatable)"))
    pull.add_argument("--passed", action="store_true", help=_("only pull tasks that passed all quality gates"))
    action("cancel", cancel_command, _("stop authoring and free the job's resources"))


def _read_requirements(context: Context, value: str) -> str:
    stripped = value.strip()
    if stripped.startswith("@") and len(stripped) > 1:
        path = context.path(stripped[1:])
        if not path.is_file():
            raise invalid_input(_("{path} is not a file").format(path=stripped[1:]))
        content = path.read_text(encoding="utf-8").strip()
        if not content:
            raise invalid_input(_("{path} is empty").format(path=stripped[1:]))
        return content
    if not stripped:
        raise usage(_("--requirements is empty"))
    return stripped


def _written(ready: int, target: int) -> str:
    return ngettext("{ready}/{target} task written", "{ready}/{target} tasks written", target).format(ready=ready, target=target)


def _invalid(reason: str) -> CliError:
    return CliError("invalid_response", _("AutoBench answered with incomplete data: {reason}").format(reason=reason), UNAVAILABLE)


def _job(raw: dict[str, Any]) -> dict[str, Any]:
    try:
        identifier = raw["id"]
        status = raw["status"]
        if not _JOB.fullmatch(identifier) or not isinstance(status, str):
            raise _invalid(_("the job id or state is wrong"))
        return {**raw, "job_id": identifier, "state": status}
    except (KeyError, TypeError, ValueError) as error:
        raise _invalid(_("the job's state is missing")) from error


def _result(job: dict[str, Any], *, message_id: str | None = None, created: bool = False, waited: bool = False) -> Result:
    lines = [_("Authoring job {job}  {state}").format(job=job["job_id"], state=job["state"])]
    if "ready_count" in job and "target_count" in job:
        lines.append(_written(job["ready_count"], job["target_count"]))
    passed_tasks = job.get("passed_tasks")
    reworking_tasks = job.get("reworking_tasks")
    if isinstance(passed_tasks, list) and (passed_tasks or reworking_tasks):
        summary = f"passed: {len(passed_tasks)}"
        if isinstance(reworking_tasks, list) and reworking_tasks:
            summary += f"  reworking: {len(reworking_tasks)}"
        if isinstance(job.get("shortfall_count"), int) and job["shortfall_count"] > 0:
            summary += f"  shortfall: {job['shortfall_count']}"
        if isinstance(job.get("estimated_remaining_sec"), (int, float)):
            summary += f"  eta: ~{int(job['estimated_remaining_sec'])}s"
        lines.append(summary)
    if job["state"] == "input_required":
        feedback = job.get("lead_feedback")
        if not isinstance(feedback, dict) or not isinstance(feedback.get("summary"), str):
            raise _invalid(_("the items to confirm are missing"))
        for field in ("questions", "blocked_reasons"):
            items = feedback.get(field)
            if not isinstance(items, list) or not all(isinstance(item, str) and item.strip() for item in items):
                raise _invalid(_("lead_feedback.{field} is malformed").format(field=field))
        details = [*feedback["questions"], *feedback["blocked_reasons"]]
        if not details:
            raise _invalid(_("there is no question to answer and no reason it is blocked"))
        lines.extend([feedback["summary"], *details, _("Reply with se benchmark author send {job} <content>").format(job=job["job_id"])])
    if job.get("error_code"):
        lines.append(job["error_code"])
    data: dict[str, Any] = {"job": job}
    if message_id is not None:
        data["message_id"] = message_id
    return Result(data=data, lines=lines, brief=job["job_id"] if created else job["state"],
                  exit_code=FAILED if waited and job["state"] in ENDED_BADLY else 0)


async def _read_job(client: Client, job_id: str) -> dict[str, Any]:
    return _job(await client.get("/v1/jobs/{job_id}", engine="autobench", path={"job_id": job_id}))


async def _watch(context: Context, client: Client, job: dict[str, Any]) -> dict[str, Any]:
    """Reads the job until it needs a person or ends, printing a line whenever its state or count changes."""
    if job["state"] in SETTLED:
        return job
    last: list[str] = []

    def report(reading: dict[str, Any]) -> None:
        line = _("Authoring job {job}  {state}").format(job=reading["job_id"], state=reading["state"])
        if "ready_count" in reading and "target_count" in reading:
            line += "  " + _written(reading["ready_count"], reading["target_count"])
        if line not in last:
            context.out.progress(line)
            last[:] = [line]

    resume = f"se benchmark author status {job['job_id']} --watch"
    hint = _("job {job} goes on in the cloud; this computer stopped waiting. To wait again: {resume}").format(job=job["job_id"], resume=resume)
    with while_waiting(hint, job_id=job["job_id"], resume=[resume]):
        return await read_until(lambda: _read_job(client, job["job_id"]), lambda reading: reading["state"] in SETTLED,
                                interval=context.poll, patience=context.patience, on_reading=report)


async def _send(context: Context, args: argparse.Namespace, text: str, settings: dict[str, Any], job_id: str | None) -> Result:
    files = [context.path(value) for value in args.files or []]
    if not text and not files:
        raise usage(_("no requirements and no materials: give --requirements or --file"))
    for path in files:
        if not path.is_file():
            raise invalid_input(_("no material file at {path}").format(path=path))
    if len({p.name for p in files}) != len(files):
        raise invalid_input(_("two material files have the same name"))
    attachments: list[dict[str, str]] = []
    intent: list[Any] = [settings, text]
    async with context.client() as client:
        async def upload(path: Path) -> dict[str, Any]:
            material = await client.post("/v1/materials", engine="autobench", query={"filename": path.name},
                                         content=chunks(path), headers={"content-length": str(path.stat().st_size)})
            if not isinstance(material, dict) or not isinstance(material.get("material_id"), str):
                raise _invalid(_("the material upload has no id"))
            if not isinstance(material.get("sha256"), str) or not _DIGEST.fullmatch(material["sha256"]) or material.get("filename") != path.name:
                raise _invalid(_("the material receipt's file name or digest is invalid"))
            return material

        # Keep receipt order stable for idempotent retries. Drain cancelled streams before closing the client.
        for offset in range(0, len(files), 4):
            batch = files[offset:offset + 4]
            uploads = [asyncio.create_task(upload(path)) for path in batch]
            try:
                receipts = await asyncio.gather(*uploads)
            finally:
                for task in uploads:
                    task.cancel()
                await asyncio.gather(*uploads, return_exceptions=True)
            for path, material in zip(batch, receipts, strict=True):
                attachments.append({"material_id": material["material_id"], "filename": path.name})
                intent.append({"sha256": material["sha256"], "filename": path.name})
        with delivery(context, "autobench", [job_id, intent], args.message_id) as message_id:
            try:
                if job_id is None:
                    payload = {**settings, **({"requirements": text} if text else {}),
                               **({"materials": attachments} if attachments else {})}
                    raw = await client.post("/v1/jobs", engine="autobench", json=payload, idempotency_key=message_id)
                else:
                    payload = {"content": text, **settings, **({"materials": attachments} if attachments else {})}
                    raw = await client.post("/v1/jobs/{job_id}/comments", engine="autobench",
                                            path={"job_id": job_id}, json=payload, idempotency_key=message_id)
            except (ApiError, ApiConnectionError) as error:
                raise unanswered(error, _("no receipt came back; run the same command again with --message-id {message_id}").format(message_id=message_id),
                                 message_id=message_id, job_id=job_id) from error
            job = _job(raw)
            if job_id is None and args.wait:
                return _result(await _watch(context, client, job), message_id=message_id, created=True, waited=True)
            return _result(job, message_id=message_id, created=job_id is None)


async def start_command(context: Context, args: argparse.Namespace) -> Result:
    if args.base_version and not args.name:
        raise usage(_("--base-version needs --name"))
    if args.output is not None and not args.dry_run:
        raise usage(_("--output requires --dry-run"))
    if args.sample_dir is not None and not args.dry_run:
        raise usage(_("--sample-dir requires --dry-run"))
    request = _read_requirements(context, args.requirements) if args.requirements else ""
    select_split(args, args.title + " " + request)
    language = task_language(request or args.title, args.language)
    if request or args.files:
        with task_locale(language):
            note = _("Write task titles, instructions, descriptions and reference answers in English. Preserve commands and field names.")
        request = (request + "\n\n" + note).strip()
    settings = {"title": args.title, "driver": args.driver, "total_count": args.count,
                "auto_verify_sandbox": not args.no_verify, **_options(args)}
    for key, value in (("model", args.model), ("dataset_name", args.name), ("base_version", args.base_version),
                       ("quality_rounds", args.quality_rounds), ("max_target_score", args.max_target_score)):
        if value is not None:
            settings[key] = value
    if args.target_driver or args.target_model or args.target_agent:
        if not (args.target_driver and args.target_model):
            raise usage(_("the target agent needs both --target-driver and --target-model"))
        settings["target"] = {"agent": args.target_driver, "model": args.target_model}
        if args.target_agent:
            settings["target"]["harness"] = args.target_agent
    if args.dry_run:
        if not request:
            raise usage(_("no requirements and no materials: give --requirements or --file"))
        split = settings.get("auto_split", {}).get("ratios")
        preview = {"language": language, "ratios": split}
        if args.sample_dir is not None:
            from .check import init_task
            sample = context.path(args.sample_dir)
            if args.output is not None:
                output = context.path(args.output)
                if output.exists() or output.is_symlink() or not output.parent.is_dir() or output.resolve().is_relative_to(sample.resolve()):
                    raise invalid_input(_("Choose a new preview file outside the sample directory."))
            init_task(sample, args.sample_dir, language)
        if args.output is not None:
            dest = context.path(args.output)
            if args.requirements and args.requirements.startswith("@") and dest.resolve() == context.path(args.requirements[1:]).resolve():
                raise usage(_("Choose an output different from the requirements file."))
            try:
                write_whole(dest, json.dumps(preview) + "\n")
            except OSError as error:
                raise invalid_input(str(error)) from error
        return Result(data=preview,
                      lines=[_("Task language: {language}; split: {split}").format(language=language, split=split or "default")])
    return await _send(context, args, request, settings, None)


async def message_command(context: Context, args: argparse.Namespace) -> Result:
    if not args.content.strip():
        raise usage(_("the content is empty: write what to send"))
    fields: dict[str, Any] = {}
    if args.task_id is not None:
        fields["task_id"] = args.task_id
    if args.severity is not None:
        fields["severity"] = args.severity
    if args.immediate:
        fields["immediate"] = True
    return await _send(context, args, args.content, fields, args.job_id)


async def status_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        job = await _read_job(client, args.job_id)
        if args.watch:
            return _result(await _watch(context, client, job), waited=True)
        return _result(job)


async def cancel_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        raw = await client.post("/v1/jobs/{job_id}/cancel", engine="autobench", path={"job_id": args.job_id})
        return _result(_job(raw))


async def list_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        result = await client.get("/v1/jobs", engine="autobench")
    jobs = result["jobs"]
    table = Table(headers=[_("Job"), _("State"), _("Title")], rows=[[job["id"], job["status"], job["title"]] for job in jobs])
    return Result(data=result, table=table, brief=" ".join(job["id"] for job in jobs))


async def comments_command(context: Context, args: argparse.Namespace) -> Result:
    """The job's comments; under a person's comment, the authoring agent's reply on how it resolved it."""
    async with context.client() as client:
        listed = await client.get("/v1/jobs/{job_id}/comments", engine="autobench", path={"job_id": args.job_id},
                                  query={"task_id": args.task_id, "unresolved_only": "true" if args.open else None},
                                  model=models.ListJobCommentsResponse200)
    lines = []
    for comment in listed.comments:
        where = comment.task_id if isinstance(comment.task_id, str) else _("whole draft")
        state = _("resolved") if comment.resolved else comment.queue_status
        lines.append(f"{comment.id}  {where}  {state}  {comment.content}")
        if isinstance(comment.resolution, str):
            lines.append(_("  Reply: {reply}").format(reply=comment.resolution))
    return Result(data=listed.to_dict(), lines=lines or [_("This job has no comments yet")], brief=str(len(listed.comments)))


async def tasks_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        result = await client.get("/v1/jobs/{job_id}/tasks", engine="autobench", path={"job_id": args.job_id}, query={"ready_only": args.ready_only})
    rows = [[task["task_id"], task["title"], task["status"],
             "  ".join(f"{kind} {item['status']}" for kind, item in task["checks"].items()) if "checks" in task else ""]
            for task in result["tasks"]]
    table = Table(headers=[_("Task"), _("Title"), _("State"), _("Checks")], rows=rows)
    return Result(data=result, lines=[_written(result["ready_count"], result["target_count"])], table=table, brief=str(result["ready_count"]))


async def show_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        result = await client.get("/v1/jobs/{job_id}/tasks/{task_id}/files", engine="autobench", path={"job_id": args.job_id, "task_id": args.task_id})
    if not args.include_solution:
        result["files"] = {name: text for name, text in result["files"].items() if not name.startswith(("solution/", "tests/"))}
    files = result["files"]
    names = _(", ").join(sorted(files))
    return Result(data=result, lines=[f"{args.task_id}  {names}", files["instruction.md"]], brief=args.task_id)


def _place(tasks: list[str], unpacked: Path, into: Path, job_id: str) -> None:
    """Renames the unpacked tasks into `into`, all or none: what was put down before a rename failed
    is taken back, and what could not be is said."""
    placed: list[str] = []
    try:
        for name in tasks:
            (unpacked / name).rename(into / name)
            placed.append(name)
    except OSError as error:
        stuck = []
        for name in placed:
            try:
                (into / name).rename(unpacked / name)
            except OSError as back:
                stuck.append(_("{name} ({error})").format(name=name, error=back))
        message = (_("could not put job {job}'s tasks in {into}: {error}; these could not be taken back and are still in {into}: {stuck}") if stuck
                   else _("could not put job {job}'s tasks in {into}: {error}; none of them were placed"))
        raise CliError("tasks_unplaced", message.format(job=job_id, into=into, error=error, stuck=_(", ").join(stuck)), USAGE) from error


async def pull_command(context: Context, args: argparse.Namespace) -> Result:
    if not _JOB.fullmatch(args.job_id):
        raise usage(_("the job id must start with job-"))
    into = context.path(args.output or args.job_id)
    if into.exists() and not into.is_dir():
        raise invalid_input(_("{path} is not a directory").format(path=into))
    requested = set(args.task_ids or [])
    async with context.client() as client:
        passed_set: set[str] | None = None
        if args.passed:
            job = await _read_job(client, args.job_id)
            raw_passed = job.get("passed_tasks")
            if not isinstance(raw_passed, list):
                raise _invalid(_("the job does not report passed_tasks"))
            passed_set = {tid for tid in raw_passed if isinstance(tid, str)}
        result = await client.get("/v1/jobs/{job_id}/drafts", engine="autobench", path={"job_id": args.job_id})
        if result["job_id"] != args.job_id or not isinstance(result["tasks"], list):
            raise _invalid(_("the draft list does not match the request"))
        drafts = {}
        for task in result["tasks"]:
            tid = task["task_id"]
            if not isinstance(tid, str) or not _TASK.fullmatch(tid) or tid in drafts or not _DIGEST.fullmatch(task["sha256"]):
                raise _invalid(_("a draft's task id or digest is invalid"))
            if requested and tid not in requested:
                continue
            if passed_set is not None and tid not in passed_set:
                continue
            drafts[tid] = task["sha256"]
        if not drafts:
            raise CliError("draft_not_found", _("no matching draft to pull"), REFUSED)
        names = list(drafts)
        collisions = [name for name in names if (into / name).exists() or (into / name).is_symlink()]
        if collisions:
            raise CliError("tasks_exist", _("{path} already has files with the same names; pick another directory with -o").format(path=into), USAGE,
                           extra={"conflicts": collisions})
        into.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=into.parent) as work:
            staged = Path(work) / "tasks"
            staged.mkdir()
            for tid, sha in drafts.items():
                package = Path(work) / "task.tar.gz"
                await download_draft_task(client, args.job_id, tid, sha, package)
                _unpack(package, staged / tid, tid)
                if not (staged / tid / "task.toml").is_file():
                    raise CliError("draft_invalid", _("task {task} has no task.toml").format(task=tid), INTEGRITY)
            if into.exists():
                _place(names, staged, into, args.job_id)
            else:
                staged.rename(into)
    return Result(data={"job_id": args.job_id, "tasks": list(drafts), "directory": str(into)},
                  lines=[ngettext("Pulled {count} task to {path}; publish with: se benchmark push {path} --name <name> --version <version> --default",
                                  "Pulled {count} tasks to {path}; publish with: se benchmark push {path} --name <name> --version <version> --default",
                                  len(drafts)).format(count=len(drafts), path=into)], brief=str(into))

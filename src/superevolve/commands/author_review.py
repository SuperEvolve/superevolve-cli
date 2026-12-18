"""Preview, start, cancel and inspect an AutoBench review. A review starts the plan its preview
estimated (`--plan`, the preview's plan_digest) or nothing. Only a signed-in member may waive."""

from __future__ import annotations

import argparse
import re
from typing import Any
from urllib.parse import quote

from superevolve_sdk import ApiConnectionError, ApiError, models

from ..context import Context
from ..errors import REFUSED, CliError, unanswered, usage
from ..i18n import _, ngettext
from ..output import Result
from .delegate import delivery

ROOT = "/v1/jobs/{job_id}/reviews"
ITEM = ROOT + "/{review_id}"


def register(actions: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    review = actions.add_parser("review", parents=[common], help=_("estimate, start and read an in-depth review on demand, then pick the task changes it suggests"))
    commands = review.add_subparsers(dest="review_action", metavar=_("<action>"), required=True)

    def action(name: str, handler: Any, help_text: str, *, review_id: bool = True) -> argparse.ArgumentParser:
        parser = commands.add_parser(name, parents=[common], help=help_text)
        parser.add_argument("job_id")
        if review_id:
            parser.add_argument("review_id")
        parser.set_defaults(handler=handler)
        return parser

    action("preview", preview, _("estimate how many new strong- and weak-model trials and review batches it takes, and give the plan digest to start it with"), review_id=False)
    starting = action("start", start, _("start a paid review of the drafts that passed the basic checks, on the plan the preview estimated (--plan)"), review_id=False)
    starting.add_argument("--plan", required=True, metavar="DIGEST", help=_(
        "the plan digest preview gave; if the drafts or the review settings changed since, nothing starts (review_plan_changed): run preview again"))
    starting.add_argument("--request-id", help=_("follow up on the same review by hand; a retry of the original command after a dropped connection reuses it by itself"))
    action("cancel", cancel, _("stop a review that is still running; trials already started are charged as usual"))
    action("show", show, _("show the report, its risks and the suggested changes"))
    applying = action("apply", apply, _("pick suggestions and submit them as comments that change the tasks"))
    applying.add_argument("--task", dest="task_ids", required=True, action="append", help=_("take this task's suggestions; may be given more than once"))
    applying.add_argument("--comment", help=_("a comment to submit with the picked suggestions"))
    action("waive", waive, _("check whether a signed-in member can waive this task in the console")).add_argument("--task", dest="task_id", required=True)


async def preview(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        estimate = await client.get(ROOT, engine="autobench", path={"job_id": args.job_id}, model=models.AuthoringReviewPreview)
    lines = [_("Tasks: {tasks}, estimated new trials: {trials}, review batches: {batches}").format(
                 tasks=estimate.task_count, trials=estimate.new_trials, batches=estimate.checker_batches),
             _("To start on this estimate: se benchmark review start {job} --plan {plan}").format(job=args.job_id, plan=estimate.plan_digest)]
    return Result(data=estimate.to_dict(), lines=lines, brief=estimate.plan_digest)


def _report(review: models.AuthoringReview) -> Result:
    lines = [_("Review {review}  draft revision {revision}  {state}").format(review=review.review_id, revision=review.revision, state=review.state)]
    if review.stale:
        lines.append(_("The report is out of date; review the current draft again"))
    if review.code:
        lines.append(review.code)
    for task in review.tasks:
        strong, weak = (str(score) if score is not None else _("not scored") for score in (task.strong_score, task.weak_score))
        line = _("{task}  {state}  strong {strong}  weak {weak}").format(task=task.task_id, state=task.state, strong=strong, weak=weak)
        lines.append(line + (_("  reused") if task.reused else ""))
        lines.extend(f"  {value}" for value in (task.code, task.reason, *task.suggestions) if value)
    return Result(data=review.to_dict(), lines=lines, brief=review.review_id)


async def start(context: Context, args: argparse.Namespace) -> Result:
    if args.request_id is not None and not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", args.request_id):
        raise usage(_("--request-id takes 1 to 128 letters, digits, underscores or hyphens"))
    async with context.client() as client:
        with delivery(context, "autobench", ["review", args.job_id, args.plan], args.request_id, flag="--request-id") as request_id:
            try:
                review = await client.post(ROOT, engine="autobench", path={"job_id": args.job_id}, json={"request_id": request_id, "plan_digest": args.plan},
                                           model=models.AuthoringReview)
            except (ApiConnectionError, ApiError) as error:
                raise unanswered(error, _("no receipt came back; run the same command again with --request-id {key}").format(key=request_id),
                                 review_request_id=request_id, job_id=args.job_id) from error
            return _report(review)


async def cancel(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        review = await client.post(ITEM + "/cancel", engine="autobench", path={"job_id": args.job_id, "review_id": args.review_id}, model=models.AuthoringReview)
    return _report(review)


async def show(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        review = await client.get(ITEM, engine="autobench", path={"job_id": args.job_id, "review_id": args.review_id}, model=models.AuthoringReview)
    return _report(review)


async def apply(context: Context, args: argparse.Namespace) -> Result:
    body = {"task_ids": args.task_ids}
    if args.comment is not None:
        body["comment"] = args.comment
    async with context.client() as client:
        applied = await client.post(ITEM + "/comments", engine="autobench", path={"job_id": args.job_id, "review_id": args.review_id}, json=body,
                                    model=models.AppliedAuthoringReview)
    count = len(args.task_ids)
    sent = ngettext("Sent the suggestions for {count} task to AutoBench", "Sent the suggestions for {count} tasks to AutoBench", count).format(count=count)
    return Result(data=applied.to_dict(), lines=[sent], brief=" ".join(applied.comment_ids))


async def waive(context: Context, args: argparse.Namespace) -> Result:
    # The CLI's sole credential is a bearer key. Never turn one into a browser approval.
    async with context.client() as client:
        review = await client.get(ITEM, engine="autobench", path={"job_id": args.job_id, "review_id": args.review_id}, model=models.AuthoringReview)
    if review.stale:
        raise CliError("review_stale", _("the report is out of date: review the current draft again first"), REFUSED)
    item = next((task for task in review.tasks if task.task_id == args.task_id), None)
    if item is None:
        raise CliError("task_not_found", _("this task is not in the report"), REFUSED)
    if item.state != "failed" or review.state in ("running", "cancelled"):
        raise CliError("not_waivable", _("only a specific defect the review found can be waived"), REFUSED)
    path = f"/console/benchmarks/jobs/{quote(args.job_id, safe='')}"
    console = context.settings.console
    url = f"{console}{path}" if console else None
    message = _("a member must sign in to the console, check {task} and give the reason for the waiver. Job page: {page}").format(task=args.task_id, page=url or path)
    raise CliError("human_approval_required", message, REFUSED,
                   extra={"job_id": args.job_id, "review_id": args.review_id, "task_id": args.task_id, "console_path": path, "console_url": url})

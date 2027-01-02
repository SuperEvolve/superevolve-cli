"""The questions of a benchmark: put in, changed and taken out one at a time or together, and the version they make.

A table, a directory of tasks and these commands all write the same questions. No version is made by a change: the next
evaluation, evolution or download makes one of what the benchmark holds then."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from pathlib import Path
from typing import Any

import httpx

from superevolve_sdk import ApiError, Client

from ..comparison import directory as comparisons
from ..comparison_files import send_these
from ..comparison_store import bring_together
from ..comparison_tasks import has_table
from ..comparison_work import carry
from ..context import Context
from ..errors import REFUSED, UNAVAILABLE, CliError, invalid_input, usage
from ..i18n import _, ngettext
from ..output import Result, Table
from .benchmark_policy import DATASET_NAME
from .table import signed_in

ROUTE = "/v1/benchmarks/{name}/questions"
GROUPS = ("added", "changed", "unchanged", "removed", "conflicts")
WORDS = ("title", "category", "split", "instruction")


def register(actions: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    question = actions.add_parser("question", parents=[common], help=_("list, add, change and remove the questions of a benchmark")).add_subparsers(
        dest="question_action", metavar=_("<action>"), required=True)
    listed = question.add_parser("list", parents=[common], help=_("the questions as they are now, and what each still lacks"))
    listed.add_argument("name", help=_("the benchmark's name"))
    listed.set_defaults(handler=list_command)
    add = question.add_parser("add", parents=[common], help=_("put questions in; one sent again is there once"))
    add.add_argument("name", help=_("the benchmark's name"))
    add.add_argument("--create", action="store_true", help=_("make the benchmark when there is none of this name"))
    add.add_argument("--as", dest="called", metavar="NAME", help=_("the question's own name in the benchmark; one is given when it is left out"))
    _fields(add)
    add.set_defaults(handler=add_command)
    edit = question.add_parser("edit", parents=[common], help=_("change a question: what is not given stays"))
    edit.add_argument("name", help=_("the benchmark's name"))
    edit.add_argument("question", nargs="?", help=_("the question's name or id"))
    edit.add_argument("--revision", type=int, help=_("the revision the change was made from: a question changed since is left as it is"))
    _fields(edit)
    edit.set_defaults(handler=edit_command)
    remove = question.add_parser("rm", parents=[common], help=_("take questions out; earlier evaluations keep them"))
    remove.add_argument("name", help=_("the benchmark's name"))
    remove.add_argument("questions", nargs="+", metavar="QUESTION", help=_("the question's name or id"))
    remove.set_defaults(handler=remove_command)
    publish = actions.add_parser("publish", parents=[common], help=_("make a version of what the benchmark holds now, or name the one there is when nothing changed"))
    publish.add_argument("name", help=_("the benchmark's name"))
    publish.set_defaults(handler=publish_command)


def _fields(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--from", dest="source", metavar="FILE.json", help=_(
        'several at once: [{"name", "title", "instruction", "criteria": [...], "answer": "..." or "answer_files": [...], "materials": {"environment/data.csv": "data.csv"}}]; files are read beside it'))
    parser.add_argument("--title", help=_("the title shown in the table"))
    parser.add_argument("--instruction", metavar="TEXT|@FILE", help=_("what is asked"))
    parser.add_argument("--criterion", dest="criteria", action="append", metavar="TEXT", help=_("one thing a good answer does; repeat for more. They replace the ones there are, and one that keeps its words keeps its scores"))
    parser.add_argument("--answer", metavar="TEXT|@FILE", help=_("the expected answer, in words"))
    parser.add_argument("--answer-file", dest="answer_files", action="append", metavar="FILE", help=_("the expected answer, as a file; repeat for more"))
    parser.add_argument("--material", dest="materials", action="append", metavar="PATH=FILE", help=_("a file the question comes with, and its place under environment/; repeat for more. They replace the ones there are"))
    parser.add_argument("--category", help=_("the kind of question"))
    parser.add_argument("--split", help=_("the split it belongs to"))


def _read(context: Context, value: str | None) -> str | None:
    if value is None or not value.startswith("@"):
        return value
    try:
        return context.path(value[1:]).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise invalid_input(_("{path} cannot be read: {error}").format(path=value[1:], error=error)) from error


class _Files:
    """The files named by the questions, each once, by its content."""

    def __init__(self) -> None:
        self.found: dict[str, Path] = {}

    def add(self, path: Path) -> dict[str, Any]:
        if not path.is_file():
            raise invalid_input(_("{path} is not a file").format(path=path))
        with path.open("rb") as file:
            sha = hashlib.file_digest(file, "sha256").hexdigest()
        self.found[sha] = path
        return {"sha256": sha, "size": path.stat().st_size}


def _question(one: dict[str, Any], beside: Path, files: _Files) -> dict[str, Any]:
    """A question as the service takes it, from what was written of it."""
    if extra := set(one) - {*WORDS, "name", "question", "revision", "criteria", "answer", "answer_files", "materials"}:
        raise invalid_input(_("a question has no {fields}").format(fields=_(", ").join(sorted(extra))))
    told = {key: one[key] for key in (*WORDS, "name", "question", "revision", "criteria") if one.get(key) is not None}
    if one.get("answer") is not None and one.get("answer_files"):
        raise usage(_("the expected answer is words or files, not both"))
    if one.get("answer") is not None:
        told["baseline"] = {"text": one["answer"]}
    elif one.get("answer_files"):
        told["baseline"] = {"files": [{"name": Path(each).name, **files.add(beside / each)} for each in one["answer_files"]]}
    if one.get("materials") is not None:
        told["materials"] = [{"path": at if at.startswith("environment/") else f"environment/{at}", **files.add(beside / each)} for at, each in one["materials"].items()]
    return told


def _written(context: Context, args: argparse.Namespace, files: _Files) -> list[dict[str, Any]]:
    """The questions the command names, from --from or from its own flags."""
    own = {**{key: getattr(args, key) for key in ("title", "category", "split", "criteria", "answer_files")},
           "instruction": _read(context, args.instruction), "answer": _read(context, args.answer)}
    if args.materials:
        pairs = [one.partition("=") for one in args.materials]
        if any(not at or not path for at, _eq, path in pairs):
            raise usage(_("write --material as PATH=FILE"))
        own["materials"] = {at: path for at, _eq, path in pairs}
    own = {key: value for key, value in own.items() if value is not None}
    if args.source is None:
        return [_question(own, context.cwd, files)]
    if own or getattr(args, "called", None) or getattr(args, "question", None):
        raise usage(_("--from has everything about its questions: leave the other flags out"))
    path = context.path(args.source)
    try:
        told = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise invalid_input(_("{path} cannot be read: {error}").format(path=args.source, error=error)) from error
    told = told if isinstance(told, list) else [told]
    if not told or not all(isinstance(one, dict) for one in told):
        raise invalid_input(_("{path} has no questions").format(path=args.source))
    return [_question(one, path.parent, files) for one in told]


async def settled(context: Context, name: str) -> None:
    """What was changed in its table on this computer is in the workspace before anything reads the benchmark there."""
    root = comparisons(context.home)
    carry(root, name)
    if not has_table(root, name):
        return
    place, told = signed_in(context), {}
    if not place:
        raise invalid_input(_("Run se login first: a benchmark is kept in your workspace"))
    if await asyncio.to_thread(bring_together, root, name, place, told=told) is False:
        raise CliError("unavailable", _("The workspace could not be reached, so your last changes are not in the benchmark. Run this again."), UNAVAILABLE, extra=told)


async def made(client: Client, name: str) -> dict[str, Any] | None:
    """The version of what the benchmark holds now. None for one that is not this workspace's own, or that this key may only use."""
    try:
        return await client.post("/v1/benchmarks/{name}/versions", path={"name": name}, json={})
    except ApiError as error:
        if error.status in (403, 404, 405):
            return None
        raise


def left_out(version: dict[str, Any] | None) -> list[str]:
    """The questions that are not in a version, and why; and those in it that are graded as before their criteria were changed."""
    some = (version or {}).get("left_out") or []
    why = {"no_criteria": _("no criteria")}
    lines = [ngettext("{count} question is not in it:", "{count} questions are not in it:", len(some)).format(count=len(some)),
             *(f"  {one['question']}: {why.get(one['reason'], one['reason'])}" for one in some)] if some else []
    if before := (version or {}).get("graded_as_before"):
        lines.append(_("Graded as before, because only the criteria were changed and not the program that grades them: {questions}").format(questions=_(", ").join(before)))
    return lines


def taken(name: str, view: dict[str, Any]) -> list[str]:
    """What became of the questions sent, the same after a directory and after single questions."""
    some = {group: view.get(group) or [] for group in GROUPS}
    lines = [_("Saved: {name}, revision {revision}").format(name=name, revision=view["revision"]),
             _("Sent {sent}: {added} added, {changed} changed, {unchanged} unchanged, {removed} removed, {conflicts} in conflict").format(
                 sent=sum(map(len, some.values())), **{group: len(found) for group, found in some.items()})]
    for one in some["conflicts"]:
        if isinstance(one, str):
            lines.append(_("  {question}: another question has this name already, and was left as it is").format(question=one))
        else:
            lines.append(_("  {question}: changed by somebody else since (now revision {current}), and was left as it is").format(question=one["name"], current=one.get("current", "?")))
    lines.append(ngettext("{count} question now", "{count} questions now", view["count"]).format(count=view["count"]))
    return lines


async def _changed(context: Context, name: str, changes: list[dict[str, Any]], files: _Files, create: bool = False) -> Result:
    if files.found:
        place = signed_in(context)
        context.out.progress(ngettext("sending {count} file…", "sending {count} files…", len(files.found)).format(count=len(files.found)))

        def send() -> None:
            with httpx.Client() as client:
                send_these(files.found, name, place, client)
        try:
            await asyncio.to_thread(send)
        except httpx.HTTPError as error:
            raise CliError("unavailable", _("A file could not be sent, and no question was changed. Run this again: what arrived is not sent twice."), UNAVAILABLE) from error
    async with context.client() as client:
        view = await client.post(ROUTE, path={"name": name}, json={"changes": changes, **({"create": True} if create else {})})
    return Result(data=view, lines=taken(name, view), brief=str(view["revision"]), exit_code=REFUSED if view["conflicts"] else 0)


async def add_command(context: Context, args: argparse.Namespace) -> Result:
    if not DATASET_NAME.match(args.name):
        raise invalid_input(_("{name} cannot be a benchmark name: use 2 to 63 lowercase letters, digits and hyphens, and choose another with --name").format(name=args.name))
    files = _Files()
    some = _written(context, args, files)
    if args.called:
        some[0]["name"] = args.called
    if any(not one.get("instruction") for one in some):
        raise invalid_input(_("every question added needs its instruction"))
    await settled(context, args.name)
    return await _changed(context, args.name, [{"op": "add", **one} for one in some], files, args.create)


async def edit_command(context: Context, args: argparse.Namespace) -> Result:
    files = _Files()
    some = _written(context, args, files)
    if args.question:
        some[0] |= {"question": args.question, **({"revision": args.revision} if args.revision is not None else {})}
    for one in some:
        if "question" not in one and "name" in one:
            one["question"] = one.pop("name")
    if any("question" not in one for one in some):
        raise usage(_("say which question to change: its name or id"))
    if any(not set(one) - {"question", "revision"} for one in some):
        raise usage(_("say what to change, for example --instruction or --criterion"))
    await settled(context, args.name)
    return await _changed(context, args.name, [{"op": "edit", **one} for one in await _revised(context, args.name, some)], files)


async def remove_command(context: Context, args: argparse.Namespace) -> Result:
    await settled(context, args.name)
    return await _changed(context, args.name, [{"op": "remove", **one} for one in await _revised(context, args.name, [{"question": one} for one in args.questions])], _Files())


async def _revised(context: Context, name: str, some: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each with the revision it is changed from: the one it has now, unless another was named."""
    if all("revision" in one for one in some):
        return some
    async with context.client() as client:
        now = (await client.get(ROUTE, path={"name": name}))["questions"]
    found = {key: one["revision"] for one in now for key in (one["name"], one["question_id"])}
    if missing := [one["question"] for one in some if one["question"] not in found]:
        raise invalid_input(_("{name} has no question {questions}").format(name=name, questions=_(", ").join(missing)))
    return [{"revision": found[one["question"]], **one} for one in some]


async def list_command(context: Context, args: argparse.Namespace) -> Result:
    await settled(context, args.name)
    async with context.client() as client:
        view = await client.get(ROUTE, path={"name": args.name})
    lacks = {"question": _("what is asked"), "criteria": _("criteria")}
    rows = [[one["name"], one["title"] or "", str(len(one["criteria"])), _("yes") if one["baseline"] else "", str(len(one["files"])), _(", ").join(lacks.get(each, each) for each in one["lacks"]), str(one["revision"])] for one in view["questions"]]
    return Result(data=view, lines=[_("{name}, revision {revision}").format(name=args.name, revision=view["revision"])], brief=str(view["count"]),
                  table=Table(headers=[_("Question"), _("Title"), _("Criteria"), _("Expected answer"), _("Files"), _("Lacks"), _("Revision")], rows=rows))


async def publish_command(context: Context, args: argparse.Namespace) -> Result:
    """The one thing done about versions on purpose; whatever uses the benchmark makes its own."""
    await settled(context, args.name)
    async with context.client() as client:
        version = await client.post("/v1/benchmarks/{name}/versions", path={"name": args.name}, json={})
    tag = version.get("version_tag") or f"v{version['version']}"
    head = _("Version {version} of {name}, {tasks} questions") if version["made"] else _("Nothing changed since version {version} of {name}, {tasks} questions")
    return Result(data=version, lines=[head.format(version=tag, name=args.name, tasks=version["tasks"]), *left_out(version)], brief=f"{args.name}@{tag}")

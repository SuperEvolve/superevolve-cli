"""se dataset push|pull|list|show|rm|import|sync, se bench, se runtimes: benchmarks, their versions and splits."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import tarfile
import tempfile
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

from superevolve_sdk import UploadProgress, download_dataset, models, upload_dataset

from .. import text
from ..context import Context, packed, write_whole
from ..errors import FAILED, INTEGRITY, REFUSED, UNAVAILABLE, USAGE, CliError, invalid_input, usage, while_waiting
from ..i18n import _, ngettext
from ..output import Result, Table
from .check import Checked, advice, await_check, package_tasks, run_check
from .dataset_git import benchmark_dir, import_source, parse_git_source, read_benchmark_toml, shallow_checkout

# BeginDatasetUploadRequest.name in the contract.
DATASET_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}$")
# What a pulled directory carries (getDatasetDownload in the contract): the workspace, dataset and
# version it came from. A push of it goes to that workspace unless --workspace names another, and the
# service checks all three (workspace_mismatch, dataset_conflict); it registers the directory only
# while that version is the latest, and the push writes the version it registered back, so its next
# push goes on from there. A directory that was not pulled stays a plain upload.
BASE_FILE = Path(".superevolve") / "dataset.json"


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    dataset = subcommands.add_parser("dataset", parents=[common], help=_("upload, list and delete your benchmarks")).add_subparsers(dest="action", metavar=_("<action>"), required=True)
    push = dataset.add_parser("push", parents=[common], help=_("upload a benchmark directory as a new version (run it again to resume); a pulled directory registers only while the version it came from is still the latest, and changed tasks are checked in the cloud first"))
    push.add_argument("directory", help=_("the benchmark directory: one subdirectory per task, optionally with splits.json"))
    push.add_argument("--name", help=_("the benchmark's name; defaults to the directory's name (lowercase letters, digits, hyphens), or for a pulled directory the benchmark it came from"))
    push.add_argument("--description", help=_("a one-line description"))
    push.add_argument("--runtime", help=_("the sandbox runtime this benchmark's tasks use by default (see se runtimes)"))
    push.add_argument("--auto-split", metavar="SPLIT=RATIO,...", help=_("without splits.json, split by these ratios, e.g. train=0.6,dev=0.2,test=0.2"))
    push.add_argument("--stratify", metavar="FIELD,...", help=_("task.toml [metadata] fields to stratify by, comma-separated (with --auto-split)"))
    push.add_argument("--seed", type=int, help=_("the random seed for splitting (with --auto-split; the service picks one by default)"))
    push.add_argument("--version", dest="version_tag", help=_("an immutable version tag (e.g. v0.1, v0.2-smoke, v1.0); counts up by itself when left out"))
    push.add_argument("-m", "--message", dest="commit_message", default="", help=_("what changed in this version"))
    push.set_defaults(handler=push_command)
    pull = dataset.add_parser("pull", parents=[common], help=_("download a version's tasks, splits and version record"))
    pull.add_argument("name")
    pull.add_argument("--version", help=_("a version number or tag (e.g. v0.1, 2); defaults to the latest"))
    pull.add_argument("--to", help=_("the directory to put it in; defaults to ./<benchmark>, and must not exist or be empty"))
    pull.set_defaults(handler=pull_command)
    listing = dataset.add_parser("list", parents=[common], help=_("the benchmarks you uploaded, their versions and the space used"))
    listing.set_defaults(handler=list_command)
    show = dataset.add_parser("show", parents=[common], help=_("every version of one benchmark"))
    show.add_argument("name")
    show.set_defaults(handler=show_command)
    remove = dataset.add_parser("rm", parents=[common], help=_("delete one version for good, or without --version the whole benchmark"))
    remove.add_argument("name")
    remove.add_argument("--version", help=_("a version number, or latest for the latest version only"))
    remove.add_argument("--yes", action="store_true", help=_("accepted as before; se never asks for confirmation"))
    remove.set_defaults(handler=remove_command)
    imp = dataset.add_parser("import", parents=[common], help=_("import a benchmark from a GitHub repository (public or private) or a local Git repository, recording the commit it came from"))
    imp.add_argument("source", help=_("a GitHub URL (/tree/<ref>/<subpath> works too), git@github.com:owner/repo, owner/repo or a local Git path"))
    imp.add_argument("--ref", help=_("a branch, tag or 40-character commit; defaults to the repository's default branch"))
    imp.add_argument("--subpath", help=_("the benchmark's directory inside the repository; defaults to its root"))
    imp.add_argument("--name", help=_("the benchmark's name; defaults to the id in benchmark.toml, else the directory's or repository's name"))
    imp.add_argument("--description", help=_("a one-line description; defaults to the one in benchmark.toml"))
    imp.add_argument("--runtime", help=_("the sandbox runtime this benchmark's tasks use by default (see se runtimes)"))
    imp.add_argument("--auto-split", metavar="SPLIT=RATIO,...", help=_("without splits.json, split by these ratios, e.g. train=0.6,dev=0.2,test=0.2"))
    imp.add_argument("--stratify", metavar="FIELD,...", help=_("task.toml [metadata] fields to stratify by, comma-separated (with --auto-split)"))
    imp.add_argument("--seed", type=int, help=_("the random seed for splitting (with --auto-split; the service picks one by default)"))
    imp.add_argument("--version", dest="version_tag", help=_("an immutable version tag (e.g. v0.1, v0.2-smoke, v1.0); counts up by itself when left out"))
    imp.add_argument("-m", "--message", dest="commit_message", default="", help=_("what changed in this version"))
    imp.set_defaults(handler=import_command)
    sync = dataset.add_parser("sync", parents=[common], help=_("check the upstream Git repository of an imported benchmark, and register a new version when it has a new commit"))
    sync.add_argument("name", help=_("the name of a benchmark imported into this workspace"))
    sync.add_argument("--ref", help=_("the upstream branch or tag; defaults to the source_ref recorded at import"))
    # The service answers the runtime with the benchmark but not the ratios it was split by: a benchmark
    # split by ratios is synced only with them given again (_refuse_lost_ratios).
    sync.add_argument("--auto-split", metavar="SPLIT=RATIO,...", help=_("without splits.json, split new tasks by these ratios; give the ones the benchmark was split by, which the service does not return"))
    sync.add_argument("--stratify", metavar="FIELD,...", help=_("task.toml [metadata] fields to stratify by, comma-separated (with --auto-split)"))
    sync.add_argument("--seed", type=int, help=_("the random seed for splitting (with --auto-split; the service picks one by default)"))
    sync.add_argument("--version", dest="version_tag", help=_("an immutable version tag (e.g. v0.1, v0.2-smoke, v1.0); counts up by itself when left out"))
    sync.add_argument("-m", "--message", dest="commit_message", default="", help=_("what changed in this version"))
    sync.set_defaults(handler=sync_command)

    bench = subcommands.add_parser("bench", parents=[common], help=_("list the benchmarks you can use, their tasks and task details (--json / --jsonl give the full records)"))
    bench.add_argument("name", nargs="?", help=_("a benchmark name or version id; leave it out to list every benchmark you can use"))
    bench.add_argument("-s", "--split", help=_("only this split; with --tasks/--metadata, leave it out for every split you can see"))
    bench.add_argument("--tasks", action="store_true", help=_("list the benchmark's tasks (--split is optional)"))
    bench.add_argument("--metadata", action="store_true", help=_("list tasks with their full task.toml [metadata] (implies --tasks)"))
    bench.add_argument("--task", dest="task_id", metavar="TASK_ID", help=_("show one task in full (instruction.md, metadata, files and version)"))
    bench.add_argument("--jsonl", action="store_true", help=_("print one full JSON object per line, ready to pipe into jq or rg"))
    bench.add_argument("--version", help=_("a version number or tag; defaults to the latest"))
    bench.set_defaults(handler=bench_command)
    envs = subcommands.add_parser("environments", parents=[common], help=_("the environment versions, packages and drivers this workspace can use"))
    envs.set_defaults(handler=environments_command)
    runtimes = subcommands.add_parser("runtimes", parents=[common], help=_("the sandbox runtimes benchmarks and tasks can use"))
    runtimes.set_defaults(handler=runtimes_command)
    models_cmd = subcommands.add_parser("models", parents=[common], help=_("the priced models the platform's model gateway offers now (provider/model)"))
    models_cmd.set_defaults(handler=models_command)


def _ratios(value: str) -> dict[str, float]:
    ratios: dict[str, float] = {}
    for part in value.split(","):
        split, _sep, ratio = part.partition("=")
        try:
            ratios[split.strip()] = float(ratio)
        except ValueError:
            raise usage(_("--auto-split {value}: write it as train=0.6,dev=0.2,test=0.2").format(value=value)) from None
        if not split.strip():
            raise usage(_("--auto-split {value}: write it as train=0.6,dev=0.2,test=0.2").format(value=value))
    return ratios


def _split_options(args: argparse.Namespace) -> dict[str, Any]:
    """auto_split from --auto-split, --stratify and --seed; nothing without --auto-split."""
    if args.auto_split is None:
        if args.stratify is not None or args.seed is not None:
            raise usage(_("--stratify and --seed go with --auto-split"))
        return {}
    auto: dict[str, Any] = {"ratios": _ratios(args.auto_split)}
    if args.seed is not None:
        auto["seed"] = args.seed
    if args.stratify is not None:
        auto["stratify"] = [field.strip() for field in args.stratify.split(",") if field.strip()]
    return {"auto_split": auto}


def _options(args: argparse.Namespace) -> dict[str, Any]:
    options: dict[str, Any] = {}
    if args.description is not None:
        options["description"] = args.description
    if args.runtime is not None:
        # se runtimes cannot contain @. An environment ref belongs to the task package.
        if "@" in args.runtime:
            raise usage(_("--runtime takes a runtime se runtimes lists. Leave it out and put the environment version in the authoring requirements or the task's environment/se-environment.json."))
        options["runtime"] = args.runtime
    return {**options, **_split_options(args)}


def version_line(version: models.DatasetVersion) -> list[str]:
    lines = [ngettext("  v{version}  {tasks} task ({splits})  {size}  {when}", "  v{version}  {tasks} tasks ({splits})  {size}  {when}", version.tasks).format(
        version=version.version, tasks=version.tasks, splits=text.splits(version.splits.additional_properties), size=text.size(version.size), when=text.when(version.created_at))]
    if version.holdout:
        lines.append(_("        held out: {splits}").format(splits=_(", ").join(version.holdout)))
    return lines


def _base(directory: Path) -> dict[str, Any] | None:
    """The directory's BASE_FILE when it has one: the push takes its dataset name and workspace as
    defaults, and the service checks the file as it registers the directory."""
    path = directory / BASE_FILE
    if not path.is_file():
        return None
    try:
        base = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise invalid_input(_("{path} cannot be read: {error}. se dataset pull wrote it: to push back to the benchmark it came from, pull again; to save a new benchmark, delete it and name one with --name").format(path=path, error=error)) from error
    if not isinstance(base, dict):
        raise invalid_input(_("{path} was not written by se dataset pull: to push back to the benchmark it came from, pull again; to save a new benchmark, delete it and name one with --name").format(path=path))
    return base


def _field(base: dict[str, Any] | None, key: str) -> str | None:
    value = None if base is None else base.get(key)
    return value if isinstance(value, str) else None


def _write_base(directory: Path, name: str, version: int, workspace_id: str) -> None:
    """BASE_FILE after a push: the version just registered, written whole or not at all."""
    path = directory / BASE_FILE
    try:
        write_whole(path, json.dumps({"name": name, "version": version, "workspace_id": workspace_id}, ensure_ascii=False, indent=2) + "\n")
    except OSError as error:
        raise CliError("base_unwritten", _("version {version} is registered, but {path} could not be written: {error}. Before the next push, se dataset pull {name} into a new directory and move your changes there").format(version=version, path=path, error=error, name=name), USAGE) from error


async def push_command(context: Context, args: argparse.Namespace) -> Result:
    directory = context.path(args.directory)
    if not directory.is_dir():
        raise invalid_input(_("{directory} is not a directory").format(directory=args.directory))
    base = _base(directory)
    ignored = [flag for flag, value in (("--description", args.description), ("--runtime", args.runtime), ("--auto-split", args.auto_split), ("--stratify", args.stratify), ("--seed", args.seed)) if value is not None]
    if base is not None and ignored:
        raise invalid_input(_("a pulled directory registers as its splits.json says, so {flags} have no effect: change the description, runtime and splits in {path}").format(flags=_(", ").join(ignored), path=directory / "splits.json"))
    name = args.name or _field(base, "name") or directory.name
    if not DATASET_NAME.match(name):
        raise invalid_input(_("{name} cannot be a benchmark name: use 2 to 63 lowercase letters, digits and hyphens, and choose another with --name").format(name=name))
    options = _options(args)
    version_tag = getattr(args, "version_tag", None)
    commit_message = (getattr(args, "commit_message", "") or "").strip()
    if commit_message:
        options["commit_message"] = commit_message
    if version_tag:
        options["version_tag"] = version_tag
    started = time.monotonic()

    def report(step: UploadProgress) -> None:
        if step.phase == "hashing" and step.done == step.total:
            context.out.progress(_("checksums done ({size} in all)").format(size=text.size(step.total)))
        elif step.phase == "sending" and step.total:
            context.out.progress(_("uploading part {done}/{total} ({seconds}s so far)").format(done=step.done, total=step.total, seconds=f"{time.monotonic() - started:.0f}"))
        elif step.phase == "checking":
            context.out.progress(_("the service is checking and registering it…"))

    async def send() -> models.DatasetUpload:
        context.out.progress(_("packing…"))
        with packed(directory) as package, while_waiting(_("run the same se dataset push again to go on: parts the service has are not sent again, and a check under way is waited for")):
            async with context.client(workspace_id=_field(base, "workspace_id")) as client:
                return await upload_dataset(client, package, name=name, options=options, on_progress=report, poll_interval=context.poll, patience=context.patience)

    upload = await send()
    if upload.state == "failed" and upload.error_code == "check_required":
        # Changed tasks of a pulled directory join only once a check passed: check them, then push again.
        named = _named(upload)
        checks = await _check_changed(context, directory, named, _field(base, "workspace_id"))
        failing = [task for checked in checks for task in checked.failing_in({task.task_id for task in named})]
        if failing:
            lines = [ngettext("{name} was not registered: {count} changed task did not pass its check; fix it and push again", "{name} was not registered: {count} changed tasks did not pass their checks; fix them and push again", len(failing)).format(name=name, count=len(failing)),
                     *[line for checked in checks for line in checked.lines()], *advice(failing)]
            return Result(data={"upload": upload.to_dict(), "checks": [checked.to_dict() for checked in checks]}, lines=lines, brief="check_failed", exit_code=FAILED)
        context.out.progress(_("all passed; pushing again…"))
        upload = await send()
    pushed = _pushed(upload, name, based=base is not None)
    if upload.state == "ready" and isinstance(upload.result, models.DatasetVersion):
        result_ver = upload.result
        if base is not None:
            _write_base(directory, name, result_ver.version, result_ver.workspace_id)
    return pushed


async def _upload_checked_out_dir(
    context: Context,
    target: Path,
    *,
    name: str,
    options: dict[str, Any],
) -> models.DatasetUpload:
    started = time.monotonic()

    def report(step: UploadProgress) -> None:
        if step.phase == "hashing" and step.done == step.total:
            context.out.progress(_("checksums done ({size} in all)").format(size=text.size(step.total)))
        elif step.phase == "sending" and step.total:
            context.out.progress(_("uploading part {done}/{total} ({seconds}s so far)").format(done=step.done, total=step.total, seconds=f"{time.monotonic() - started:.0f}"))
        elif step.phase == "checking":
            context.out.progress(_("the service is checking and registering it…"))

    context.out.progress(_("packing…"))
    with packed(target) as package, while_waiting(_("run the same se dataset import/sync again to go on: parts the service has are not sent again")):
        async with context.client() as client:
            return await upload_dataset(
                client,
                package,
                name=name,
                options=options,
                on_progress=report,
                poll_interval=context.poll,
                patience=context.patience,
            )


def _source_options(source: models.BenchmarkSource | None, commit: str, display: models.BenchmarkDisplayMetadata | None) -> dict[str, Any]:
    """The begin request's provenance: the commit, the Git source (all of repo, ref and subpath, or
    none) and the plaza metadata."""
    options: dict[str, Any] = {"commit_sha": commit}
    if source is not None:
        options |= {"source_repo": source.repo, "source_ref": source.ref, "source_subpath": source.subpath}
    if display is not None:
        options["display_metadata"] = display.to_dict()
    return options


def _version_options(args: argparse.Namespace) -> dict[str, Any]:
    options: dict[str, Any] = {"version_tag": args.version_tag} if args.version_tag else {}
    message = args.commit_message.strip()
    return options | ({"commit_message": message} if message else {})


async def import_command(context: Context, args: argparse.Namespace) -> Result:
    source = import_source(args.source, cwd=context.cwd, ref_override=args.ref, subpath_override=args.subpath)
    options = _options(args) | _version_options(args)
    with tempfile.TemporaryDirectory(prefix="se-git-import-") as tmp:
        checkout = Path(tmp) / "repo"
        context.out.progress(_("fetching {source}…").format(source=source.label))
        commit, ref = shallow_checkout(source, checkout, context.environ)
        target = benchmark_dir(checkout, source.subpath, _("the repository has no directory {subpath}: name the benchmark's directory with --subpath").format(subpath=source.subpath))
        display, manifest_desc, manifest_id = read_benchmark_toml(target)
        name = args.name or manifest_id or source.default_name
        if not DATASET_NAME.match(name):
            raise invalid_input(_("{name} cannot be a benchmark name: use 2 to 63 lowercase letters, digits and hyphens, and choose another with --name").format(name=name))
        recorded = None if source.repo is None else models.BenchmarkSource(repo=source.repo, ref=ref, commit=commit, subpath=source.subpath)
        description = {"description": manifest_desc} if manifest_desc and "description" not in options else {}
        upload = await _upload_checked_out_dir(context, target, name=name, options=options | description | _source_options(recorded, commit, display))
    pushed = _pushed(upload, name, based=False)
    lines = pushed.lines
    if recorded is None and pushed.exit_code == 0:
        lines = [*lines, _("{source} is a local repository, so no source is recorded and se dataset sync cannot follow it: import from GitHub to sync").format(source=source.clone_url)]
    return replace(pushed, data={**pushed.data, "commit": commit, "source": None if recorded is None else recorded.to_dict()}, lines=lines)


async def _refuse_lost_ratios(context: Context, benchmark: models.Benchmark) -> None:
    """The catalog answers a benchmark's runtime but not the ratios its version was split by, and
    without them the service splits new tasks by its default: when the latest version was split by
    ratios, a sync needs them given again."""
    async with context.client() as client:
        dataset = await client.get("/v1/datasets/{name}", path={"name": benchmark.name}, model=models.Dataset)
    latest = max(dataset.versions, key=lambda item: item.version)
    if latest.split_source == "auto":
        raise usage(_("version {version} of {name} was split by ratios, which the service does not return: give them again with --auto-split (and --stratify and --seed, if they were given)").format(version=latest.version, name=benchmark.name))


async def sync_command(context: Context, args: argparse.Namespace) -> Result:
    split = _split_options(args)
    async with context.client() as client:
        catalog = await client.get("/v1/benchmarks", model=models.ListBenchmarksResponse200)
    matched = next((item for item in catalog.benchmarks if item.name == args.name and item.owner != "builtin"), None)
    if matched is None:
        raise invalid_input(_("this workspace has no benchmark {name}: import it first with se dataset import").format(name=args.name))
    recorded = matched.source
    if isinstance(recorded, dict):
        raise CliError("invalid_answer", _("the service answered the source of benchmark {name} in a shape se does not know: {source}").format(name=args.name, source=recorded), UNAVAILABLE)
    if not isinstance(recorded, models.BenchmarkSource):
        raise invalid_input(_("benchmark {name} has no Git source recorded, so it cannot be synced: import it from a GitHub repository with se dataset import").format(name=args.name))
    try:
        source = parse_git_source(recorded.repo, ref_override=args.ref or recorded.ref, subpath_override=recorded.subpath)
    except CliError as error:
        raise invalid_input(_("benchmark {name} records a source se cannot fetch ({repo}, directory {subpath}): import it again from GitHub with se dataset import").format(
            name=args.name, repo=recorded.repo, subpath=recorded.subpath)) from error

    with tempfile.TemporaryDirectory(prefix="se-git-sync-") as tmp:
        checkout = Path(tmp) / "repo"
        context.out.progress(_("checking upstream {source}…").format(source=source.label))
        commit, ref = shallow_checkout(source, checkout, context.environ)
        if commit == recorded.commit:
            return Result(
                data={"name": args.name, "synced": False, "up_to_date": True, "commit": commit, "source": recorded.to_dict()},
                lines=[_("Benchmark {name} is up to date ({commit}); nothing to sync").format(name=args.name, commit=commit[:12])],
                brief=commit,
            )
        target = benchmark_dir(checkout, source.subpath, _("the upstream repository no longer has directory {subpath}: import it again with se dataset import --subpath").format(subpath=source.subpath))
        display, manifest_desc, _manifest_id = read_benchmark_toml(target)
        if not split:
            await _refuse_lost_ratios(context, matched)
        fetched = models.BenchmarkSource(repo=recorded.repo, ref=ref, commit=commit, subpath=source.subpath)
        # What the benchmark was registered with carries over: its runtime, and its description unless
        # the upstream benchmark.toml gives one, which is followed as upstream's.
        kept = {"description": manifest_desc or matched.description} | ({"runtime": matched.runtime} if matched.runtime is not None else {})
        options = kept | split | _version_options(args) | _source_options(fetched, commit, display)
        upload = await _upload_checked_out_dir(context, target, name=args.name, options=options)
    pushed = _pushed(upload, args.name, based=False)
    # Content the service already has is not registered again, and its version keeps the commit it
    # was registered with: nothing was synced.
    synced = upload.state == "ready" and upload.already_registered is not True
    return replace(pushed, data={**pushed.data, "synced": synced, "previous_commit": recorded.commit, "commit": commit,
                                 "source": (fetched if synced else recorded).to_dict()})


def _named(upload: models.DatasetUpload) -> list[models.InvalidTask]:
    if not isinstance(upload.invalid_tasks, list):
        raise CliError("invalid_answer", _("the service asked for a check first (check_required) but did not say which tasks"), UNAVAILABLE)
    return upload.invalid_tasks


async def _check_changed(context: Context, directory: Path, named: list[models.InvalidTask], workspace_id: str | None) -> list[Checked]:
    """The checks check_required asks for: those still running are waited for, never started again
    (a push run again after it gave up waiting goes on waiting), the other tasks checked now."""
    running = sorted({task.check_id for task in named if isinstance(task.check_id, str)})
    fresh = [task.task_id for task in named if not isinstance(task.check_id, str)]
    # The ids come from the service and become paths: only the directory's own task directories.
    local = {path.name for path in directory.iterdir() if path.is_dir()}
    strange = [task_id for task_id in fresh if task_id not in local]
    if strange:
        raise CliError("invalid_answer", _("the service wants {tasks} checked, which are not task directories in {directory}").format(tasks=_(", ").join(strange), directory=directory), UNAVAILABLE)
    then = _("wait a while, then run the same se dataset push: it waits for checks still running and never checks again")
    checks = []
    async with context.client(workspace_id=workspace_id) as client:
        for check_id in running:
            context.out.progress(_("check {check} is still running; waiting for it…").format(check=check_id))
            view = await client.get("/v1/checks/{check_id}", path={"check_id": check_id}, model=models.Check)
            checks.append(await await_check(context, client, check_id, view.nop_run_id, view.oracle_run_id, then))
        if fresh:
            context.out.progress(ngettext("{count} changed task has not been checked; checking it in the cloud first…", "{count} changed tasks have not been checked; checking them in the cloud first…", len(fresh)).format(count=len(fresh)))
            package, temporary = package_tasks(directory, fresh)
            try:
                checks.append(await run_check(context, client, package, len(fresh), then))
            finally:
                for path in temporary:
                    shutil.rmtree(path)
    return checks


def _pushed(upload: models.DatasetUpload, name: str, *, based: bool) -> Result:
    """The result of an upload. `based`: the upload is based on a version (a pulled directory, a job's
    drafts), which the hints for workspace_mismatch and dataset_conflict are about."""
    data = {"upload": upload.to_dict()}
    if upload.state == "failed":
        lines = [_("{name} was not registered: {error} ({code})").format(name=name, error=upload.error, code=upload.error_code)]
        for task in upload.invalid_tasks if isinstance(upload.invalid_tasks, list) else []:
            lines.append(f"  {task.task_id}: {task.error}")
        if based and upload.error_code == "workspace_mismatch":
            lines.append(_("this directory was pulled from another workspace: push it back there with --workspace; to save it here as a new benchmark, delete its .superevolve/dataset.json first"))
        if based and upload.error_code == "dataset_conflict":
            lines.append(_("the benchmark has a newer version than the one you pulled. Pull the latest into another directory (se dataset pull {name} --to <new directory>), move your changes there, and push that directory").format(name=name))
        return Result(data=data, lines=lines, brief=str(upload.error_code), exit_code=FAILED)
    if upload.state != "ready" or not isinstance(upload.result, models.DatasetVersion):
        raise CliError("invalid_answer", _("the upload stopped at {state}, which is neither ready nor failed").format(state=upload.state), UNAVAILABLE)
    version = upload.result
    head = (_("same content as version {version}, already registered; no new version:").format(version=version.version) if upload.already_registered is True
            else _("✓ Registered benchmark {name}:").format(name=version.name))
    first_split = next(iter(version.splits.additional_properties), None)
    lines = [head, *version_line(version)]
    if first_split is not None:
        lines.append(_("Run it: se run {name}@{version} --split {split} --limit 3").format(name=version.name, version=version.version, split=first_split))
    return Result(data=data, lines=lines, brief=f"{version.name}@{version.version}")


def _unpack(package: Path, into: Path, name: str) -> None:
    """Unpacks a pulled version into `into` (new): regular files and directories alone, as the
    service packs it, each path inside the directory."""
    try:
        with tarfile.open(package, "r:gz") as archive:
            odd = sorted(member.name for member in archive.getmembers() if not (member.isfile() or member.isdir()))
            if odd:
                raise CliError("dataset_archive_invalid", _("the archive of {name} holds entries that are not plain files or directories: {entries}").format(name=name, entries=_(", ").join(odd)), INTEGRITY)
            if any(".git" in Path(member.name.casefold()).parts for member in archive.getmembers()):
                raise CliError("dataset_archive_invalid", _("the archive of {name} holds Git metadata").format(name=name), INTEGRITY)
            archive.extractall(into, filter="data")
    except (tarfile.TarError, EOFError, OSError) as error:
        raise CliError("dataset_archive_invalid", _("the archive of {name} cannot be unpacked: {error}").format(name=name, error=error), INTEGRITY) from error


async def pull_command(context: Context, args: argparse.Namespace) -> Result:
    into = context.path(args.to or args.name)
    if into.exists() and (not into.is_dir() or any(into.iterdir())):
        raise CliError("directory_not_empty", _("{directory} is not empty, and pulled tasks are not mixed with anything else: choose another --to, or move it away first").format(directory=into), REFUSED)
    # Unpacked beside the target and renamed into place, so the target holds the whole version or
    # nothing: a conversation's directory is on the member's Filespace, the system's temporary one is not.
    try:
        into.parent.mkdir(parents=True, exist_ok=True)
        scratch = Path(tempfile.mkdtemp(prefix=f".{into.name}.pull-", dir=into.parent))
    except OSError as error:
        raise CliError("tasks_unplaced", _("cannot put tasks in {directory}: {error}").format(directory=into.parent, error=error), USAGE) from error
    try:
        package = scratch / "dataset.tar.gz"
        async with context.client() as client:
            version = await download_dataset(client, args.name, package, version=args.version)
            unpacked = scratch / "dataset"
            _unpack(package, unpacked, args.name)
            base = _base(unpacked)
            workspace_id = _field(base, "workspace_id")
            if base is None or base.get("name") != args.name or base.get("version") != version or workspace_id is None:
                raise CliError("invalid_answer", _("the pulled version record does not match the benchmark asked for"), INTEGRITY)
        if into.exists():
            into.rmdir()
        unpacked.rename(into)
    except BaseException as error:
        try:
            shutil.rmtree(scratch)
        except OSError as cleanup:
            error.add_note(f"{scratch} could not be removed: {cleanup}")
        raise
    shutil.rmtree(scratch)
    splits = json.loads((into / "splits.json").read_text(encoding="utf-8"))["splits"]
    counts = {split: len(ids) for split, ids in splits.items()}
    lines = [
        ngettext("✓ Pulled {name} v{version}: {count} task ({splits}), in {directory}", "✓ Pulled {name} v{version}: {count} tasks ({splits}), in {directory}", sum(counts.values())).format(
            name=args.name, version=version, count=sum(counts.values()), splits=text.splits(counts), directory=into),
        _("When you are done, push it back: se dataset push {directory}. It registers only while version {version} is still the latest; if someone pushed a newer version meanwhile, it does not (dataset_conflict)").format(directory=into, version=version),
        _("Put new tasks in one of the splits in splits.json; the description and runtime are changed there too"),
    ]
    return Result(data={"workspace_id": workspace_id, "name": args.name, "version": version, "directory": str(into), "splits": counts}, lines=lines, brief=str(into))


async def list_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        answer = await client.get("/v1/datasets", model=models.ListDatasetsResponse200)
    brief = " ".join(dataset.name for dataset in answer.datasets)
    if not answer.datasets:
        return Result(data=answer.to_dict(), lines=[_("No benchmarks uploaded yet: se dataset push <directory>")], brief=brief)
    rows = [
        [dataset.name if first else "", f"v{version.version}", str(version.tasks), _split_counts(version.splits.additional_properties, set(version.holdout or [])),
         text.size(version.size), text.when(version.created_at)]
        for dataset in answer.datasets for first, version in ((index == 0, version) for index, version in enumerate(dataset.versions))
    ]
    held = any(version.holdout for dataset in answer.datasets for version in dataset.versions)
    notes = [*([_("* {note}").format(note=text.held_out_note())] if held else []), _("Used {size}").format(size=text.size(answer.used_bytes))]
    table = Table(headers=[_("Benchmark"), _("Version"), _("Tasks"), _("Splits"), _("Size"), _("Created")], rows=rows, right=frozenset({2, 4}), notes=notes)
    return Result(data=answer.to_dict(), table=table, brief=brief)


def _split_counts(counts: dict[str, int], holdout: set[str]) -> str:
    """"train 4 · dev 2 · test 2*": each split's tasks, a held-out split marked *."""
    return " · ".join(f"{split} {count}{'*' if split in holdout else ''}" for split, count in counts.items())


async def show_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        dataset = await client.get("/v1/datasets/{name}", path={"name": args.name}, model=models.Dataset)
    lines = [dataset.name]
    for version in dataset.versions:
        lines.extend(version_line(version))
        lines.append(_("        sha256 {sha256}  splits from {source}").format(sha256=version.sha256, source=version.split_source)
                     + (_("  runtime {runtime}").format(runtime=version.runtime) if version.runtime else ""))
    return Result(data=dataset.to_dict(), lines=lines, brief=dataset.name)


async def remove_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        answer = await client.delete("/v1/datasets/{name}", path={"name": args.name}, query={"version": args.version}, model=models.DeleteDatasetResponse200)
    deleted = _(", ").join(_("v{version}").format(version=number) for number in answer.deleted_versions)
    remaining = _(", ").join(_("v{version}").format(version=number) for number in answer.remaining)
    line = (_("✓ Deleted {deleted} of {name}; remaining: {remaining}").format(deleted=deleted, name=answer.name, remaining=remaining) if answer.remaining
            else _("✓ Deleted the whole benchmark {name} ({deleted})").format(name=answer.name, deleted=deleted))
    return Result(data=answer.to_dict(), lines=[line], brief=answer.name)


SPLIT_ORDER = ("train", "dev", "test")


def bench_table(benchmarks: list[dict[str, Any]]) -> Table:
    """A row per benchmark: its version, each split's tasks (a held-out split marked *), its description."""
    seen = list(dict.fromkeys(split for benchmark in benchmarks for split in benchmark.get("splits") or {}))
    splits = [split for split in SPLIT_ORDER if split in seen] + [split for split in seen if split not in SPLIT_ORDER]
    # A split held out anywhere gets a column of marks, so that its numbers stay aligned.
    marked = {split for benchmark in benchmarks for split in benchmark.get("holdout") or [] if split in (benchmark.get("splits") or {})}
    rows = []
    for benchmark in benchmarks:
        holdout, counts, cells = set(benchmark.get("holdout") or []), benchmark.get("splits") or {}, []
        for split in splits:
            info = counts.get(split)
            count = "-" if info is None else str(info.get("count", 0) if isinstance(info, dict) else info)
            cells.append(count + ("*" if split in holdout and info is not None else " " if split in marked else ""))
        rows.append([str(benchmark.get("name", "")), f"v{benchmark.get('version')}", *cells, benchmark.get("description") or ""])
    held = bool(marked)
    return Table(headers=[_("Benchmark"), _("Version"), *splits, _("Description")], rows=rows, right=frozenset(range(2, 2 + len(splits))),
                 notes=[_("* {note}").format(note=text.held_out_note())] if held else [])


def _task_detail_lines(detail: dict[str, Any]) -> list[str]:
    lines = [f"{detail.get('name', '')}@{detail.get('version', '')}  {detail.get('task_id', '')}  [{detail.get('split', '')}]"]
    metadata = detail.get("metadata") or {}
    if metadata:
        lines.append(f"metadata: {json.dumps(metadata, ensure_ascii=False)}")
    files = detail.get("files") or []
    if files:
        lines.append("files: " + ", ".join(f"{f['path']} ({f.get('size', 0)}B)" for f in files if isinstance(f, dict) and "path" in f))
    instruction = detail.get("instruction")
    if instruction:
        lines.append("")
        lines.append(instruction.rstrip())
    return lines


def _jsonl_lines(records: list[dict[str, Any]]) -> list[str]:
    return [json.dumps(record, ensure_ascii=False) for record in records]


async def bench_command(context: Context, args: argparse.Namespace) -> Result:
    if args.jsonl and (args.json or args.quiet):
        raise usage(_("--jsonl cannot be used with --json or --quiet"))
    if args.name is None and (args.split is not None or args.version is not None or args.tasks or args.metadata or args.task_id is not None):
        raise usage(_("--split / --tasks / --metadata / --task / --version go with a benchmark name: se bench <benchmark> ..."))
    if args.task_id is not None and (args.split is not None or args.tasks or args.metadata):
        raise usage(_("--task shows one task, so it cannot be used with --split / --tasks / --metadata"))

    async with context.client() as client:
        if args.name is not None and args.task_id is not None:
            query = {"version": args.version} if args.version is not None else {}
            detail = await client.get("/v1/benchmarks/{name}/tasks/{task_id}", path={"name": args.name, "task_id": args.task_id}, query=query)
            lines = _jsonl_lines([detail]) if args.jsonl else _task_detail_lines(detail)
            return Result(data=detail, lines=lines, brief=str(detail.get("task_id", args.task_id)))

        list_tasks = args.name is not None and (args.split is not None or args.tasks or args.metadata or args.version is not None or args.jsonl)
        if list_tasks:
            query: dict[str, Any] = {}
            if args.split is not None:
                query["split"] = args.split
            if args.version is not None:
                query["version"] = args.version
            if args.metadata:
                query["include_metadata"] = "true"
            payload = await client.get("/v1/benchmarks/{name}/tasks", path={"name": args.name}, query=query)
            items = payload.get("items")
            tasks = list(payload.get("tasks") or [])
            if args.jsonl:
                if items is None and payload.get("split"):
                    items = [{"split": payload["split"], "task_id": tid} for tid in tasks]
                if not isinstance(items, list) or len(items) != len(tasks) or any(not item.get("split") for item in items):
                    raise CliError("invalid_response", _("the task list does not say each task's split"), UNAVAILABLE)
                lines = _jsonl_lines([{"benchmark": payload["benchmark"], "version": payload["version"], **item} for item in items])
            elif isinstance(items, list):
                with_metadata = any("metadata" in item for item in items)
                rows = [[item["task_id"], item["split"], *([json.dumps(item.get("metadata"), ensure_ascii=False)] if with_metadata else [])] for item in items]
                table = Table(headers=[_("Task"), _("Split"), *([_("Metadata")] if with_metadata else [])], rows=rows)
                return Result(data=payload, table=table, brief=str(payload.get("count", len(tasks))))
            else:
                lines = tasks
            return Result(data=payload, lines=lines, brief=str(payload.get("count", len(tasks))))

        catalog = await client.get("/v1/benchmarks")

    benchmarks = list(catalog.get("benchmarks") or [])
    chosen = [b for b in benchmarks if args.name in (None, b.get("name"), b.get("version_id"))]
    if args.name is not None and not chosen:
        raise CliError("benchmark_not_found", _("no benchmark {name} (se bench lists the ones you can use)").format(name=args.name), REFUSED)
    data = {**catalog, "benchmarks": chosen}
    brief = " ".join(str(b.get("name", "")) for b in chosen)
    if args.jsonl:
        return Result(data=data, lines=_jsonl_lines(chosen), brief=brief)
    if not chosen:
        return Result(data=data, lines=[_("No benchmarks you can run yet")], brief=brief)
    return Result(data=data, table=bench_table(chosen), brief=brief)


async def environments_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        answer = await client.get("/v1/environments", model=models.EnvironmentCatalog)
    brief = " ".join(env.ref for env in answer.environments)
    if not answer.environments:
        return Result(data=answer.to_dict(), lines=[_("This workspace has no preset environments.")], brief=brief)
    rows = [[env.ref, env.description, env.python, env.platform, ",".join(env.drivers),
             " ".join(f"{name}=={version}" for name, version in env.packages.to_dict().items())] for env in answer.environments]
    table = Table(headers=[_("Environment"), _("Description"), "Python", _("Platform"), _("Drivers"), _("Packages")], rows=rows)
    return Result(data=answer.to_dict(), table=table, brief=brief)


async def runtimes_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        answer = await client.get("/v1/runtimes", model=models.ListRuntimesResponse200)
    table = Table(headers=[_("Runtime"), _("Description")], rows=[[runtime.name, runtime.description] for runtime in answer.runtimes])
    return Result(data=answer.to_dict(), table=table, brief=" ".join(runtime.name for runtime in answer.runtimes))


async def models_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        answer = await client.get("/v1/models", model=models.ListModelsResponse200)
    items = answer.models
    brief = " ".join(m.id for m in items)
    if not items:
        return Result(data=answer.to_dict(), lines=[_("(the platform's model gateway has no priced models yet)")], brief=brief)
    table = Table(headers=[_("Model"), ""], rows=[[m.id, _("default") if m.is_default else ""] for m in items])
    return Result(data=answer.to_dict(), table=table, brief=brief)

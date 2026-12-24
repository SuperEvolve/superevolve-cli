"""se agent: the workspace's agents (the API calls them harnesses), as named, immutable versions: list,
show, pull, push on top of what was pulled, and anonymous candidates. Which version an evolution
project uses is Molt's (se evolve)."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
import tomllib
from collections.abc import Mapping
from dataclasses import asdict
from pathlib import Path

from superevolve_sdk import (
    DownloadedHarness,
    download_harness_archive,
    models,
    push_harness_version,
)

from ..context import Context, packed, write_whole
from ..errors import REFUSED, UNAVAILABLE, USAGE, CliError, invalid_input
from ..i18n import _, ngettext
from ..output import Result, Table
from . import agent_connect, setup
from .datasets import _unpack
from .runs import candidate_command

REF = "NAME[@vN]"


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    parser = subcommands.add_parser("agent", parents=[common], help=_("connected skills: se agent skills --json (your devices only); connect devices and manage workspace agent versions"))
    sub = parser.add_subparsers(dest="action", metavar=_("<action>"), required=True)
    listing = sub.add_parser("list", parents=[common], help=_("list the agents and their latest versions"))
    listing.set_defaults(handler=list_command)
    versions = sub.add_parser("versions", parents=[common], help=_("list every saved version of an agent"))
    versions.add_argument("name")
    versions.set_defaults(handler=versions_command)
    show = sub.add_parser("show", parents=[common], help=_("show a version's files and summary; without @vN, the latest version"))
    show.add_argument("ref", metavar=REF)
    show.set_defaults(handler=show_command)
    pull = sub.add_parser("pull", parents=[common], help=_("pull a version into an empty directory, and note its version, digest and workspace beside the directory"))
    pull.add_argument("ref", metavar=REF)
    pull.add_argument("-o", "--output", help=_("the directory to pull into; defaults to ./<name>, and must not exist or be empty"))
    pull.set_defaults(handler=pull_command)
    push = sub.add_parser("push", parents=[common], help=_("create an agent, or push back a pulled directory you edited (to the workspace it was pulled from)"))
    push.add_argument("name")
    push.add_argument("directory")
    push.add_argument("--driver", choices=tuple(models.StartEvalRunRequestAgentName),
                      help=_("the driver this version uses; defaults to the pulled version's, or for a new agent is told from the directory's files (give it when it cannot be told)"))
    push.add_argument("-m", "--message")
    push.set_defaults(handler=push_command)
    candidate = sub.add_parser("candidate", parents=[common], help=_("upload a one-off package to try (a directory or a tar.gz) and print its candidate id"))
    candidate.add_argument("path")
    candidate.set_defaults(handler=candidate_command)
    imp = sub.add_parser("import", parents=[common], help=_("import an agent from a public or private GitHub repository, with this computer's git credentials"))
    imp.add_argument("source", metavar="REPO[@REF]", help=_("a GitHub repository URL or owner/repo, optionally with @tag, @branch or @<full commit SHA>"))
    imp.add_argument("--subpath", default=".", help=_("the agent's directory in the repository; defaults to the repository's root"))
    imp.add_argument("--name", help=_("the agent's name in the workspace; defaults to the directory's or the repository's name"))
    imp.add_argument("--driver", choices=tuple(models.StartEvalRunRequestAgentName), help=_("the driver; without it, told from agent.toml or the files"))
    imp.add_argument("-m", "--message", help=_("the version's message"))
    imp.set_defaults(handler=import_command)
    sync = sub.add_parser("sync", parents=[common], help=_("fetch the upstream Git repository's latest commit and save it as a new version"))
    sync.add_argument("name", help=_("an agent imported with se agent import"))
    sync.add_argument("--ref", help=_("the upstream branch or tag; defaults to the ref of the last import"))
    sync.add_argument("--driver", choices=tuple(models.StartEvalRunRequestAgentName), help=_("the driver, instead of the last version's"))
    sync.add_argument("-m", "--message", help=_("the version's message"))
    sync.set_defaults(handler=sync_command)
    agent_connect.register(sub, common)
    setup.register(sub, common)


def version_of(ref: str) -> tuple[str, str]:
    """NAME[@vN] as the archive's path names it: the name and vN, or latest. The service checks both."""
    name, separator, version = ref.partition("@")
    return name, version if separator else "latest"


async def list_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        entries = await client.get("/v1/harnesses", model=models.ListHarnessesResponse200)
    table = Table(headers=[_("Agent"), _("Latest"), _("Driver")], rows=[[h.name, f"v{h.latest_version}", h.agent or "-"] for h in entries.harnesses])
    return Result(data=entries.to_dict(), table=table, brief=str(len(entries.harnesses)))


async def versions_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        entry = await client.get("/v1/harnesses/{name}", path={"name": args.name}, model=models.Harness)
    table = Table(headers=[_("Version"), _("Driver"), _("Source"), "SHA-256"], rows=[[f"{v.name}@v{v.version}", v.agent, v.source, v.sha256] for v in entry.versions])
    return Result(data=entry.to_dict(), table=table, brief=str(entry.latest_version))


async def show_command(context: Context, args: argparse.Namespace) -> Result:
    name, version = version_of(args.ref)
    async with context.client() as client:
        row = await client.get("/v1/harnesses/{name}/versions/{version}", path={"name": name, "version": version}, model=models.HarnessVersion)
    lines = [f"{row.name}@v{row.version}  {row.agent}  {row.sha256}"]
    lines.extend(ngettext("{path}  {size} byte", "{path}  {size} bytes", item.size).format(path=item.path, size=item.size) for item in row.files)
    return Result(data=row.to_dict(), lines=lines, brief=row.sha256)


def _receipt(directory: Path) -> Path:
    return directory.with_name(f".{directory.name}.se-harness.json")


def _save(directory: Path, base: DownloadedHarness) -> None:
    try:
        write_whole(_receipt(directory), json.dumps(asdict(base)))
    except OSError as exc:
        raise CliError("base_unwritten", _("v{version} is saved in the cloud, but its digest could not be saved on this computer: pull it again").format(version=base.version), USAGE) from exc


def _load(directory: Path, name: str) -> DownloadedHarness | None:
    """The pulled version the directory was edited from. The service checks its version, sha256,
    workspace and agent when the push arrives; this checks that it is this harness's."""
    path = _receipt(directory)
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeError) as exc:
        raise invalid_input(_("cannot read {path}").format(path=path)) from exc
    try:
        base = DownloadedHarness(**json.loads(raw))
    except (TypeError, ValueError) as exc:
        raise invalid_input(_("{path} is not a version record se agent pull wrote: pull again into a new directory").format(path=path)) from exc
    if base.name != name:
        raise invalid_input(_("{directory} was pulled from the agent {name}, so it can only be pushed back to {name}").format(directory=directory, name=base.name))
    return base


async def pull_command(context: Context, args: argparse.Namespace) -> Result:
    name, version = version_of(args.ref)
    into = context.path(args.output or name)
    if into.exists() and (not into.is_dir() or any(into.iterdir())):
        raise CliError("directory_not_empty", _("{path} is not empty: give an empty directory").format(path=into), REFUSED)
    into.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=into.parent) as tmp:
        archive = Path(tmp) / "harness.tar.gz"
        async with context.client() as client:
            base = await download_harness_archive(client, name, version, archive)
        staged = Path(tmp) / "source"
        _unpack(archive, staged, name)
        staged.rename(into)
        _save(into, base)
    return Result(data=asdict(base) | {"path": str(into)}, lines=[_("Pulled {name}@v{version} into {path}").format(name=name, version=base.version, path=into)], brief=str(into))


async def push_command(context: Context, args: argparse.Namespace) -> Result:
    directory = context.path(args.directory)
    if not directory.is_dir():
        raise invalid_input(_("{path} is not a directory: use se agent push NAME DIR").format(path=args.directory))
    base = _load(directory, args.name)
    # A pulled copy goes back to the workspace it came from, unless --workspace names another.
    with packed(directory) as archive:
        async with context.client(workspace_id=None if base is None else base.workspace_id) as client:
            row = await push_harness_version(client, args.name, archive, base=base, agent=args.driver, message=args.message)
    _save(directory, DownloadedHarness(row.workspace_id, row.name, row.version, row.sha256, row.agent))
    return Result(data=row.to_dict(), lines=[_("Saved {name}@v{version} ({agent})").format(name=row.name, version=row.version, agent=row.agent)], brief=f"{row.name}@v{row.version}")


_SAFE_SKILL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_DRIVERS = tuple(models.StartEvalRunRequestAgentName)
_SLUG_BAD_RE = re.compile(r"[^a-z0-9._-]+")
_COPY_IGNORE = shutil.ignore_patterns(".git", "__pycache__", ".DS_Store")
# owner/repo, https://github.com/owner/repo or git@github.com:owner/repo (".git" optional), then @ref,
# which may hold "/" (release/1.0).
_GITHUB_SPEC = re.compile(
    r"(?P<prefix>https://github\.com/|ssh://git@github\.com/|git@github\.com:)?"
    r"(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+?)(?:\.git)?/?(?:@(?P<ref>\S+))?"
)
_COMMIT_RE = re.compile(r"[0-9a-f]{40}")
# git ls-remote --symref: the branch a remote's HEAD points to.
_SYMREF_RE = re.compile(r"^ref: refs/heads/(\S+)\tHEAD$", re.MULTILINE)
# The variables that point git at a repository (git rev-parse --local-env-vars): inherited from a hook
# or a worktree tool, they would make git work on that repository instead of the checkout.
_GIT_REPO_ENV = frozenset({
    "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT", "GIT_OBJECT_DIRECTORY",
    "GIT_DIR", "GIT_WORK_TREE", "GIT_IMPLICIT_WORK_TREE", "GIT_GRAFT_FILE", "GIT_INDEX_FILE", "GIT_NO_REPLACE_OBJECTS",
    "GIT_REPLACE_REF_BASE", "GIT_PREFIX", "GIT_SHALLOW_FILE", "GIT_COMMON_DIR",
})


def _parse_git_spec(raw: str) -> tuple[str, str, str | None]:
    """Split REPO[@REF] into (clone_url, label, ref). GitHub only: for sync the address comes from the
    service, where any member can record one, and a local path or another host would be fetched with
    this computer's access. The label is what is stored: owner/repo, or the SSH form, which sync
    fetches over SSH again."""
    match = _GITHUB_SPEC.fullmatch(raw.strip())
    if match is None:
        raise invalid_input(_("not a GitHub repository: give owner/repo, https://github.com/owner/repo or git@github.com:owner/repo, optionally with @ref"))
    owner, repo, ref = match["owner"], match["repo"], match["ref"]
    if match["prefix"] in ("git@github.com:", "ssh://git@github.com/"):
        return f"git@github.com:{owner}/{repo}.git", f"git@github.com:{owner}/{repo}", ref
    return f"https://github.com/{owner}/{repo}.git", f"{owner}/{repo}", ref


def _derive_harness_name(repo_label: str, subpath: str) -> str:
    clean_sub = subpath.strip().strip("/")
    raw = Path(clean_sub).name if clean_sub and clean_sub != "." else Path(repo_label.rstrip("/")).name
    slug = _SLUG_BAD_RE.sub("-", raw.lower()).strip("._-")
    if not slug or slug in ("candidates", "plaza"):
        raise invalid_input(_("cannot make an agent name from {value}: give one with --name").format(value=raw))
    return slug[:64]


def _git(dest: Path, environ: Mapping[str, str], *args: str) -> str:
    """Runs git in `dest` without its hooks and returns what it printed. A failure is git_failed, with
    git's own words: GitHub did not serve the repository (the network, the address, access), a
    dependency that failed, not a mistake on the command line."""
    env = {key: value for key, value in environ.items() if key not in _GIT_REPO_ENV}
    try:
        done = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=dest, env=env, text=True, capture_output=True, check=False)
    except FileNotFoundError as exc:
        raise CliError("git_unavailable", _("git is not installed: install it, then try again"), USAGE) from exc
    if done.returncode != 0:
        raise CliError("git_failed", _("git {command} failed: {error}").format(command=args[0], error=done.stderr.strip()), UNAVAILABLE)
    return done.stdout.strip()


def _advertised(listing: str, ref: str) -> str | None:
    """The full name of `ref` among the refs git ls-remote listed: itself, else the branch, else the tag."""
    names = {line.split("\t", 1)[1] for line in listing.splitlines() if "\t" in line}
    return next((name for name in (ref, f"refs/heads/{ref}", f"refs/tags/{ref}") if name in names), None)


def _checkout_git_repo(clone_url: str, repo_label: str, ref: str | None, dest: Path, environ: Mapping[str, str]) -> tuple[str, str]:
    """Fetches the ref at depth 1 into `dest` with this computer's git credentials, without running
    hooks. Returns (commit, ref): the ref asked for; else the branch the remote's HEAD points to, or
    the commit when that HEAD is detached."""
    dest.mkdir(parents=True, exist_ok=True)
    _git(dest, environ, "init", "-q")
    _git(dest, environ, "remote", "add", "origin", clone_url)
    if ref is None:
        branch = _SYMREF_RE.search(_git(dest, environ, "ls-remote", "--symref", "origin", "HEAD"))
        ref = branch.group(1) if branch else None
        wanted = f"refs/heads/{ref}" if ref else "HEAD"
    elif _COMMIT_RE.fullmatch(ref):
        wanted = ref
    else:
        # The ref comes from the command line or, for sync, from the service, where any member can
        # record it. Given to git fetch, one that starts with "-" (--upload-pack=...) would be read as
        # an option and run a command; it goes only to ls-remote, which reads no option after the
        # remote's name (--end-of-options says so outright), and fetch gets the full name listed.
        found = _advertised(_git(dest, environ, "ls-remote", "--end-of-options", "origin", ref), ref)
        if found is None:
            raise invalid_input(_("{source} has no branch or tag named {ref}").format(source=repo_label, ref=ref))
        wanted = found
    _git(dest, environ, "fetch", "--depth=1", "origin", wanted)
    _git(dest, environ, "checkout", "-q", "FETCH_HEAD")
    commit = _git(dest, environ, "rev-parse", "HEAD")
    return commit, ref or commit


def _in_checkout(repo_root: Path, path: Path) -> bool:
    """Whether `path`, links followed, is in the checkout and out of its .git (under any case: .GIT is
    .git where names ignore case, as on macOS)."""
    root = repo_root.resolve()
    resolved = path.resolve()
    return resolved.is_relative_to(root) and ".git" not in (part.casefold() for part in resolved.relative_to(root).parts)


def _refuse_odd_links(repo_root: Path, directory: Path) -> None:
    """A link in what is copied is copied as the file it points to, so it must point to a file of the
    checkout outside .git: one out of it would upload a file of this computer, one to a directory can
    loop, one to nothing cannot be copied. The repository is refused instead."""
    root = repo_root.resolve()
    for current, names, files in os.walk(directory):
        names[:] = [name for name in names if name != ".git"]
        for entry in (*names, *files):
            path = Path(current, entry)
            if not path.is_symlink():
                continue
            try:
                target = path.resolve(strict=True)
            except (OSError, RuntimeError):  # nothing there, or a loop of links
                target = None
            if target is None or not target.is_file() or not _in_checkout(root, target):
                raise invalid_input(_("{path} in the repository links to a directory, to nothing, or out of the repository: only links to its files can be imported").format(
                    path=path.relative_to(repo_root)))


def _known_driver(declared: str | None) -> str | None:
    """The driver agent.toml names, which must be one driver: an agent is the driver it was built with,
    and the platform lists no driver it hasn't run."""
    if declared is not None and declared not in _DRIVERS:
        raise invalid_input(_("agent.toml names driver {driver}: name the one driver the agent was built with ({drivers}), or pass --driver")
                            .format(driver=declared, drivers=", ".join(_DRIVERS)))
    return declared


def _materialize_agent_bundle(repo_root: Path, subpath: str, staging: Path) -> str | None:
    """Copy subpath into staging, materialize declared shared skills, and return the driver agent.toml names, as written."""
    clean_sub = subpath.strip().strip("/")
    src_dir = repo_root if clean_sub in ("", ".") else repo_root / clean_sub
    if not src_dir.is_dir():
        raise invalid_input(_("the repository has no directory {path}").format(path=subpath))
    # For sync the subpath comes from the service: a link out of the checkout would upload this
    # computer's files, one into .git the checkout's git metadata.
    if not _in_checkout(repo_root, src_dir):
        raise invalid_input(_("{subpath} in the repository links out of it or into .git: name a directory of the repository itself").format(subpath=subpath))
    _refuse_odd_links(repo_root, src_dir)
    shutil.copytree(src_dir, staging, ignore=_COPY_IGNORE)

    inferred_driver: str | None = None
    shared_skills: list[str] = []

    agent_toml = src_dir / "agent.toml"
    if agent_toml.is_file():
        try:
            cfg = tomllib.loads(agent_toml.read_text(encoding="utf-8"))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
            raise invalid_input(_("agent.toml is not valid TOML: {error}").format(error=exc)) from exc
        if isinstance(cfg.get("driver"), str) and cfg["driver"].strip():
            inferred_driver = cfg["driver"].strip()
        if isinstance(cfg.get("uses_skills"), list):
            shared_skills.extend(str(x).strip() for x in cfg["uses_skills"] if isinstance(x, str) and x.strip())

    agent_json = src_dir / "agent.json"
    if agent_json.is_file():
        try:
            jcfg = json.loads(agent_json.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise invalid_input(_("agent.json is not valid JSON: {error}").format(error=exc)) from exc
        if isinstance(jcfg, dict) and jcfg.get("runtime") == "cowork" and isinstance(jcfg.get("skills"), list):
            shared_skills.extend(str(x).strip() for x in jcfg["skills"] if isinstance(x, str) and x.strip())

    for skill in dict.fromkeys(shared_skills):
        if not _SAFE_SKILL_RE.match(skill):
            raise invalid_input(_("invalid shared skill name: {name}").format(name=skill))
        skill_src = repo_root / "skills" / skill
        if not (skill_src / "SKILL.md").is_file() or not _in_checkout(repo_root, skill_src):
            raise invalid_input(_("the repository lacks the shared skill it declares: skills/{name}/SKILL.md").format(name=skill))
        dst = staging / "skills" / skill
        if not dst.exists():
            _refuse_odd_links(repo_root, skill_src)
            shutil.copytree(skill_src, dst, ignore=_COPY_IGNORE)

    return inferred_driver


async def import_command(context: Context, args: argparse.Namespace) -> Result:
    clone_url, repo_label, ref = _parse_git_spec(args.source)
    name = args.name or _derive_harness_name(repo_label, args.subpath)
    subpath = args.subpath.strip().strip("/") or "."
    with tempfile.TemporaryDirectory(prefix="se-harness-import-") as tmp:
        repo_dir = Path(tmp) / "repo"
        staging = Path(tmp) / "bundle"
        commit_sha, resolved_ref = _checkout_git_repo(clone_url, repo_label, ref, repo_dir, context.environ)
        declared = _materialize_agent_bundle(repo_dir, subpath, staging)
        driver = args.driver or _known_driver(declared)
        message = args.message or f"Imported from {repo_label}@{commit_sha[:7]}"
        with packed(staging) as archive:
            async with context.client() as client:
                row = await push_harness_version(
                    client, name, archive, base=None, agent=driver, message=message,
                    source="git_import", source_repo=repo_label,
                    source_ref=resolved_ref, source_commit=commit_sha, source_subpath=subpath,
                )
    done = (_("Imported {name}@v{version}  source: {source}  driver: {agent}") if row.created
            else _("No change: {name}@v{version}  source: {source}  driver: {agent}"))
    return Result(
        data=row.to_dict(),
        lines=[done.format(name=row.name, version=row.version, source=f"{repo_label}@{commit_sha[:7]}", agent=row.agent)],
        brief=f"{row.name}@v{row.version}",
    )


async def sync_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        entry = await client.get("/v1/harnesses/{name}", path={"name": args.name}, model=models.Harness)
    data = entry.to_dict()
    source_repo = data.get("source_repo")
    if not isinstance(source_repo, str) or not source_repo.strip():
        raise invalid_input(_("{name} records no upstream Git repository: import it with se agent import first").format(name=args.name))
    ref = args.ref or (data.get("source_ref") if isinstance(data.get("source_ref"), str) else None)
    subpath = data.get("source_subpath") if isinstance(data.get("source_subpath"), str) and data.get("source_subpath") else "."
    clone_url, repo_label, _ref = _parse_git_spec(source_repo)
    base = DownloadedHarness(entry.workspace_id, entry.name, entry.latest_version, str(entry.latest_sha256), str(entry.agent))
    with tempfile.TemporaryDirectory(prefix="se-harness-sync-") as tmp:
        repo_dir = Path(tmp) / "repo"
        staging = Path(tmp) / "bundle"
        commit_sha, resolved_ref = _checkout_git_repo(clone_url, repo_label, ref, repo_dir, context.environ)
        declared = _materialize_agent_bundle(repo_dir, subpath, staging)
        driver = args.driver or _known_driver(declared) or str(entry.agent)
        message = args.message or f"Synced from {repo_label}@{commit_sha[:7]}"
        with packed(staging) as archive:
            async with context.client() as client:
                row = await push_harness_version(
                    client, entry.name, archive, base=base, agent=driver, message=message,
                    source="git_import", source_repo=repo_label,
                    source_ref=resolved_ref, source_commit=commit_sha, source_subpath=subpath,
                )
    done = (_("Synced a new version {name}@v{version}  upstream: {source}") if row.created
            else _("No upstream change: {name}@v{version}  upstream: {source}"))
    return Result(
        data=row.to_dict(),
        lines=[done.format(name=row.name, version=row.version, source=f"{repo_label}@{commit_sha[:7]}")],
        brief=f"{row.name}@v{row.version}",
    )

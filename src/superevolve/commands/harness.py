"""Named, immutable harness versions of the workspace: list, show, pull, push on top of what was
pulled, and anonymous candidates. Which version an evolution project uses is Molt's (se evolve)."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import tempfile
import tomllib
from dataclasses import asdict
from pathlib import Path

from superevolve_sdk import (
    DownloadedHarness,
    download_harness_archive,
    models,
    push_harness_version,
)

from ..context import Context, packed, write_whole
from ..errors import REFUSED, USAGE, CliError, invalid_input
from ..i18n import _, ngettext
from ..output import Result, Table
from .datasets import _unpack
from .runs import candidate_command

REF = "NAME[@vN]"


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    parser = subcommands.add_parser("harness", parents=[common], help=_("manage the workspace's harnesses and their versions"))
    sub = parser.add_subparsers(dest="harness_command", required=True)
    listing = sub.add_parser("list", parents=[common], help=_("list the harnesses and their latest versions"))
    listing.set_defaults(handler=list_command)
    versions = sub.add_parser("versions", parents=[common], help=_("list every saved version of a harness"))
    versions.add_argument("name")
    versions.set_defaults(handler=versions_command)
    show = sub.add_parser("show", parents=[common], help=_("show a version's files and summary; without @vN, the latest version"))
    show.add_argument("ref", metavar=REF)
    show.set_defaults(handler=show_command)
    pull = sub.add_parser("pull", parents=[common], help=_("pull a version into an empty directory, and note its version, digest and workspace beside the directory"))
    pull.add_argument("ref", metavar=REF)
    pull.add_argument("-o", "--to")
    pull.set_defaults(handler=pull_command)
    push = sub.add_parser("push", parents=[common], help=_("create a harness, or push back a pulled directory you edited (to the workspace it was pulled from)"))
    push.add_argument("name")
    push.add_argument("directory")
    push.add_argument("--agent", choices=tuple(models.StartEvalRunRequestAgentName),
                      help=_("the driver this version uses; defaults to the pulled version's, or for a new harness is told from the directory's files (give it when it cannot be told)"))
    push.add_argument("-m", "--message")
    push.set_defaults(handler=push_command)
    candidate = sub.add_parser("candidate", parents=[common], help=_("upload a one-off package to try (a directory or a tar.gz) and print its candidate id"))
    candidate.add_argument("path")
    candidate.set_defaults(handler=candidate_command)
    imp = sub.add_parser("import", parents=[common], help="从公开或私有 GitHub 仓库导入智能体配置（复用本机 git 凭据）")
    imp.add_argument("source", metavar="REPO[@REF]", help="GitHub 仓库 URL 或 owner/repo，可附 @tag / @branch / @commit")
    imp.add_argument("--subpath", default=".", help="仓库内智能体所在子目录（默认仓库根目录）")
    imp.add_argument("--name", help="导入后的工作区配置名（默认取子目录或仓库名）")
    imp.add_argument("--agent", choices=tuple(models.StartEvalRunRequestAgentName), help="运行驱动（不写时从 agent.toml 或文件自动识别）")
    imp.add_argument("--portable", action="store_true", help="标记为跨驱动通用（portable）")
    imp.add_argument("-m", "--message", help="版本说明")
    imp.set_defaults(handler=import_command)
    sync = sub.add_parser("sync", parents=[common], help="从上游 Git 仓库拉取最新提交并发布新不可变版本")
    sync.add_argument("name", help="工作区中已导入的配置名")
    sync.add_argument("--ref", help="覆盖上游分支或 tag（默认沿用上次导入的 ref）")
    sync.add_argument("--agent", choices=tuple(models.StartEvalRunRequestAgentName), help="覆盖运行驱动")
    sync.add_argument("-m", "--message", help="版本说明")
    sync.set_defaults(handler=sync_command)


def version_of(ref: str) -> tuple[str, str]:
    """NAME[@vN] as the archive's path names it: the name and vN, or latest. The service checks both."""
    name, separator, version = ref.partition("@")
    return name, version if separator else "latest"


async def list_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        entries = await client.get("/v1/harnesses", model=models.ListHarnessesResponse200)
    table = Table(headers=[_("Harness"), _("Latest"), _("Driver")], rows=[[h.name, f"v{h.latest_version}", h.agent or "-"] for h in entries.harnesses])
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
        raise invalid_input(_("{path} is not a version record se harness pull wrote: pull again into a new directory").format(path=path)) from exc
    if base.name != name:
        raise invalid_input(_("{directory} was pulled from the harness {name}, so it can only be pushed back to {name}").format(directory=directory, name=base.name))
    return base


async def pull_command(context: Context, args: argparse.Namespace) -> Result:
    name, version = version_of(args.ref)
    into = context.path(args.to or name)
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
        raise invalid_input(_("{path} is not a directory: use se harness push NAME DIR").format(path=args.directory))
    base = _load(directory, args.name)
    # A pulled copy goes back to the workspace it came from, unless --workspace names another.
    with packed(directory) as archive:
        async with context.client(workspace_id=None if base is None else base.workspace_id) as client:
            row = await push_harness_version(client, args.name, archive, base=base, agent=args.agent, message=args.message)
    _save(directory, DownloadedHarness(row.workspace_id, row.name, row.version, row.sha256, row.agent))
    return Result(data=row.to_dict(), lines=[_("Saved {name}@v{version} ({agent})").format(name=row.name, version=row.version, agent=row.agent)], brief=f"{row.name}@v{row.version}")


_SAFE_SKILL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SLUG_BAD_RE = re.compile(r"[^a-z0-9._-]+")


def _parse_git_spec(raw: str) -> tuple[str, str, str | None]:
    """Split REPO[@REF] into (clone_url, normalized_repo_label, ref). Preserves git@host:path URLs."""
    spec = raw.strip()
    if not spec:
        raise invalid_input("请提供 Git 仓库地址（如 owner/repo 或 https://github.com/owner/repo）")
    # Only split @ref after the last path separator so SSH git@github.com:org/repo stays intact.
    ref: str | None = None
    last_slash = max(spec.rfind("/"), spec.rfind(":"))
    at_idx = spec.rfind("@")
    if at_idx > last_slash:
        spec, ref = spec[:at_idx], spec[at_idx + 1:] or None
    if re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", spec):
        return f"https://github.com/{spec}.git", spec, ref
    label = spec.removeprefix("https://github.com/").removeprefix("http://github.com/").removesuffix(".git")
    return spec, label, ref


def _derive_harness_name(repo_label: str, subpath: str) -> str:
    clean_sub = subpath.strip().strip("/")
    raw = Path(clean_sub).name if clean_sub and clean_sub != "." else Path(repo_label.rstrip("/")).name
    slug = _SLUG_BAD_RE.sub("-", raw.lower()).strip("._-")
    if not slug or slug in ("candidates", "plaza"):
        raise invalid_input(f"无法从 {raw!r} 推导合法的配置名，请通过 --name 指定")
    return slug[:64]


def _checkout_git_repo(clone_url: str, ref: str | None, dest: Path) -> tuple[str, str]:
    """Shallow-clone using user's local git credentials without executing hooks. Returns (commit_sha, resolved_ref)."""
    dest.mkdir(parents=True, exist_ok=True)
    run_git = lambda *args: subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", *args],
        cwd=dest, text=True, capture_output=True, check=False,
    )
    for step in (("init", "-q"), ("remote", "add", "origin", clone_url)):
        res = run_git(*step)
        if res.returncode != 0:
            raise invalid_input(f"git {step[0]} 失败: {res.stderr.strip()}")
    target_ref = ref or "HEAD"
    fetch = run_git("fetch", "--depth=1", "origin", target_ref)
    if fetch.returncode != 0:
        raise invalid_input(f"拉取上游仓库 {clone_url} ({target_ref}) 失败: {fetch.stderr.strip()}")
    co = run_git("checkout", "-q", "FETCH_HEAD")
    if co.returncode != 0:
        raise invalid_input(f"检出上游提交失败: {co.stderr.strip()}")
    sha_res = run_git("rev-parse", "HEAD")
    if sha_res.returncode != 0:
        raise invalid_input(f"无法读取提交 SHA: {sha_res.stderr.strip()}")
    return sha_res.stdout.strip(), target_ref


def _materialize_agent_bundle(repo_root: Path, subpath: str, staging: Path) -> tuple[bool, str | None]:
    """Copy subpath into staging, materialize declared shared skills, and infer portable/driver from agent.toml."""
    clean_sub = subpath.strip().strip("/")
    src_dir = repo_root if clean_sub in ("", ".") else repo_root / clean_sub
    if not src_dir.is_dir():
        raise invalid_input(f"仓库中不存在子目录 {subpath!r}")
    shutil.copytree(src_dir, staging, ignore=shutil.ignore_patterns(".git", "__pycache__", ".DS_Store"))

    portable = False
    inferred_driver: str | None = None
    shared_skills: list[str] = []

    agent_toml = src_dir / "agent.toml"
    if agent_toml.is_file():
        try:
            cfg = tomllib.loads(agent_toml.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise invalid_input(f"agent.toml 格式无效: {exc}") from exc
        if cfg.get("driver") == "portable" or cfg.get("portable") is True:
            portable = True
            inferred_driver = cfg.get("default_driver") or "claude"
        elif isinstance(cfg.get("driver"), str) and cfg["driver"].strip():
            inferred_driver = cfg["driver"].strip()
        if isinstance(cfg.get("uses_skills"), list):
            shared_skills.extend(str(x).strip() for x in cfg["uses_skills"] if isinstance(x, str) and x.strip())

    agent_json = src_dir / "agent.json"
    if agent_json.is_file():
        try:
            jcfg = json.loads(agent_json.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise invalid_input(f"agent.json 格式无效: {exc}") from exc
        if isinstance(jcfg, dict) and jcfg.get("runtime") == "cowork" and isinstance(jcfg.get("skills"), list):
            shared_skills.extend(str(x).strip() for x in jcfg["skills"] if isinstance(x, str) and x.strip())

    for skill in dict.fromkeys(shared_skills):
        if not _SAFE_SKILL_RE.match(skill):
            raise invalid_input(f"共享技能名无效: {skill!r}")
        skill_src = repo_root / "skills" / skill
        if not (skill_src / "SKILL.md").is_file():
            raise invalid_input(f"上游仓库缺少声明的共享技能 skills/{skill}/SKILL.md")
        dst = staging / "skills" / skill
        if not dst.exists():
            shutil.copytree(skill_src, dst, ignore=shutil.ignore_patterns(".git", "__pycache__", ".DS_Store"))

    return portable, inferred_driver


async def import_command(context: Context, args: argparse.Namespace) -> Result:
    clone_url, repo_label, ref = _parse_git_spec(args.source)
    name = args.name or _derive_harness_name(repo_label, args.subpath)
    subpath = args.subpath.strip().strip("/") or "."
    with tempfile.TemporaryDirectory(prefix="se-harness-import-") as tmp:
        repo_dir = Path(tmp) / "repo"
        staging = Path(tmp) / "bundle"
        commit_sha, resolved_ref = _checkout_git_repo(clone_url, ref, repo_dir)
        inferred_portable, inferred_driver = _materialize_agent_bundle(repo_dir, subpath, staging)
        portable = args.portable or inferred_portable
        driver = args.agent or inferred_driver
        message = args.message or f"Imported from {repo_label}@{commit_sha[:7]}"
        with packed(staging) as archive:
            async with context.client() as client:
                row = await push_harness_version(
                    client, name, archive, base=None, agent=driver, message=message,
                    portable=portable, source="git_import", source_repo=repo_label,
                    source_ref=resolved_ref, source_commit=commit_sha, source_subpath=subpath,
                )
    verb = "已导入" if row.created else "内容未变"
    return Result(
        data=row.to_dict(),
        lines=[f"{verb} {row.name}@v{row.version}  来源: {repo_label}@{commit_sha[:7]}  驱动: {row.agent}"],
        brief=f"{row.name}@v{row.version}",
    )


async def sync_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        entry = await client.get("/v1/harnesses/{name}", path={"name": args.name}, model=models.Harness)
    data = entry.to_dict()
    source_repo = data.get("source_repo")
    if not isinstance(source_repo, str) or not source_repo.strip():
        raise invalid_input(f"{args.name} 没有记录上游 Git 仓库（请先通过 se harness import 导入）")
    ref = args.ref or (data.get("source_ref") if isinstance(data.get("source_ref"), str) else None)
    subpath = data.get("source_subpath") if isinstance(data.get("source_subpath"), str) and data.get("source_subpath") else "."
    clone_url, repo_label, _ = _parse_git_spec(source_repo)
    base = DownloadedHarness(entry.workspace_id, entry.name, entry.latest_version, str(entry.latest_sha256), str(entry.agent))
    with tempfile.TemporaryDirectory(prefix="se-harness-sync-") as tmp:
        repo_dir = Path(tmp) / "repo"
        staging = Path(tmp) / "bundle"
        commit_sha, resolved_ref = _checkout_git_repo(clone_url, ref, repo_dir)
        inferred_portable, inferred_driver = _materialize_agent_bundle(repo_dir, subpath, staging)
        portable = bool(data.get("portable")) or inferred_portable
        driver = args.agent or inferred_driver or str(entry.agent)
        message = args.message or f"Synced from {repo_label}@{commit_sha[:7]}"
        with packed(staging) as archive:
            async with context.client() as client:
                row = await push_harness_version(
                    client, entry.name, archive, base=base, agent=driver, message=message,
                    portable=portable, source="git_import", source_repo=repo_label,
                    source_ref=resolved_ref, source_commit=commit_sha, source_subpath=subpath,
                )
    verb = "已同步新版本" if row.created else "上游无内容变化"
    return Result(
        data=row.to_dict(),
        lines=[f"{verb} {row.name}@v{row.version}  上游: {repo_label}@{commit_sha[:7]}"],
        brief=f"{row.name}@v{row.version}",
    )

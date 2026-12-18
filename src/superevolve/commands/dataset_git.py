"""Git source parsing, shallow checkout, and optional benchmark.toml reading for se dataset import|sync."""

from __future__ import annotations

import re
import subprocess
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from superevolve_sdk import models

from ..errors import UNAVAILABLE, USAGE, CliError, invalid_input
from ..i18n import _

COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
SSH_GITHUB_RE = re.compile(r"^git@github\.com:([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?$")
# git ls-remote --symref: the branch a remote's HEAD points to.
SYMREF_RE = re.compile(r"^ref: refs/heads/(\S+)\tHEAD$", re.MULTILINE)
# The variables that point git at a repository (git rev-parse --local-env-vars): inherited from a hook
# or a worktree tool, they would make git work on that repository instead of the checkout.
GIT_REPO_ENV = frozenset({
    "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT", "GIT_OBJECT_DIRECTORY",
    "GIT_DIR", "GIT_WORK_TREE", "GIT_IMPLICIT_WORK_TREE", "GIT_GRAFT_FILE", "GIT_INDEX_FILE", "GIT_NO_REPLACE_OBJECTS",
    "GIT_REPLACE_REF_BASE", "GIT_PREFIX", "GIT_SHALLOW_FILE", "GIT_COMMON_DIR",
})

MANIFEST = "benchmark.toml"
DISPLAY_META_STR_KEYS = ("namespace", "title", "title_zh", "domain", "source_label", "license", "homepage")
DISPLAY_META_LIST_KEYS = ("authors", "tags")


@dataclass(frozen=True)
class GitSource:
    # The source_repo recorded with the version, which sync fetches again on whichever computer runs
    # it: a remote address. None for a local repository, whose path means nothing elsewhere.
    repo: str | None
    clone_url: str     # URL or local path passed to git
    ref: str | None    # Branch, tag, or commit (None -> the remote's default branch)
    subpath: str       # "." or normalized relative path
    default_name: str  # Suggested dataset name when --name is omitted

    @property
    def label(self) -> str:
        where = self.repo or self.clone_url
        return f"{where}@{self.ref}" if self.ref else where


def _normalize_subpath(raw: str | None) -> str:
    if raw is None:
        return "."
    cleaned = raw.strip().strip("/")
    if cleaned in ("", "."):
        return "."
    parts = cleaned.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise invalid_input(_("{path} is not a valid subdirectory: write a relative path inside the repository, without . or .. parts").format(path=raw))
    return "/".join(parts)


def _slugify_name(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9-]+", "-", raw.lower()).strip("-")
    return slug[:63]


def _default_name(subpath: str, fallback: str) -> str:
    return _slugify_name(Path(subpath).name if subpath != "." else fallback)


def import_source(raw: str, *, cwd: Path, ref_override: str | None = None, subpath_override: str | None = None) -> GitSource:
    """What se dataset import fetches: a local Git repository (a path, relative to cwd, or a file://
    URL), fetched but not recorded, else a remote one (parse_git_source)."""
    text = raw.strip()
    if not text:
        raise invalid_input(_("give a Git repository, e.g. https://github.com/owner/repo or owner/repo"))
    local = (cwd / Path(text.removeprefix("file://")).expanduser()).resolve()
    if not (text.startswith(("file://", "/", "./", "../", "~")) or local.exists()):
        return parse_git_source(text, ref_override=ref_override, subpath_override=subpath_override)
    subpath = _normalize_subpath(subpath_override)
    ref = ref_override.strip() if ref_override and ref_override.strip() else None
    return GitSource(repo=None, clone_url=str(local), ref=ref, subpath=subpath, default_name=_default_name(subpath, local.name))


def parse_git_source(
    raw: str,
    *,
    ref_override: str | None = None,
    subpath_override: str | None = None,
) -> GitSource:
    """Parse a remote repository: a GitHub HTTPS/tree URL, a git@github.com SSH address, an owner/repo
    slug, or another host's https/ssh URL. Sync parses the recorded source_repo with it, so a local
    path recorded by another client is refused rather than fetched from this computer."""
    text = raw.strip()
    ref = ref_override.strip() if ref_override and ref_override.strip() else None
    subpath = _normalize_subpath(subpath_override)

    ssh_match = SSH_GITHUB_RE.match(text)
    if ssh_match:
        slug = ssh_match.group(1)
        # Recorded as given, so sync fetches over SSH again, with the key a private repository needs.
        return GitSource(
            repo=f"git@github.com:{slug}",
            clone_url=text,
            ref=ref,
            subpath=subpath,
            default_name=_default_name(subpath, slug.split("/")[-1]),
        )

    if SLUG_RE.match(text):
        slug = text.removesuffix(".git")
        return GitSource(
            repo=f"https://github.com/{slug}",
            clone_url=f"https://github.com/{slug}.git",
            ref=ref,
            subpath=subpath,
            default_name=_default_name(subpath, slug.split("/")[-1]),
        )

    parsed = urlparse(text)
    if parsed.scheme in ("https", "http", "ssh") and parsed.netloc:
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) < 2:
            raise invalid_input(_("{source} names no repository: write it as https://<host>/<owner>/<repo>").format(source=raw))
        owner = parts[0]
        repo_name = parts[1].removesuffix(".git")
        url_ref: str | None = None
        url_subpath = "."
        if len(parts) >= 4 and parts[2] == "tree":
            url_ref = parts[3]
            if len(parts) > 4:
                url_subpath = _normalize_subpath("/".join(parts[4:]))
        final_subpath = subpath if subpath_override is not None else url_subpath
        canonical = f"{parsed.scheme}://{parsed.netloc}/{owner}/{repo_name}"
        return GitSource(
            repo=canonical,
            clone_url=f"{canonical}.git" if parsed.netloc == "github.com" else canonical,
            ref=ref or url_ref,
            subpath=final_subpath,
            default_name=_default_name(final_subpath, repo_name),
        )

    raise invalid_input(_("{source} is not a repository se can fetch: give a GitHub URL, git@github.com:owner/repo, owner/repo or a local Git path").format(source=raw))


def _run_git(args: list[str], cwd: Path, env: Mapping[str, str]) -> str:
    """Runs git in `cwd` without its hooks and returns what it printed. A failure is git_failed, with
    git's own words: mostly a fetch the remote did not serve (the network, the address, access, the
    ref), so it ends as a dependency that failed, not as a mistake on the command line."""
    try:
        done = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=cwd, env=env, text=True, capture_output=True, check=False)
    except FileNotFoundError as exc:
        raise CliError("git_unavailable", _("git is not installed: install it, then try again"), USAGE) from exc
    if done.returncode != 0:
        raise CliError("git_failed", _("git {command} failed: {error}").format(command=args[0], error=done.stderr.strip()), UNAVAILABLE)
    return done.stdout.strip()


def shallow_checkout(source: GitSource, dest: Path, environ: Mapping[str, str]) -> tuple[str, str]:
    """Fetches the source's ref at depth 1 into `dest` with this computer's git credentials, without
    running hooks. Returns (commit, ref): the ref asked for; else the branch the remote's HEAD points
    to, or the commit when that HEAD is detached."""
    env = {key: value for key, value in environ.items() if key not in GIT_REPO_ENV} | {"GIT_TERMINAL_PROMPT": "0"}
    dest.mkdir(parents=True)
    _run_git(["init", "-q"], dest, env)
    # The address and ref come from the command line or, for sync, from the service, where any member
    # can record them: --end-of-options keeps one that starts with "-" (--upload-pack=...) from being
    # read as an option of git.
    _run_git(["remote", "add", "--end-of-options", "origin", source.clone_url], dest, env)
    ref = source.ref
    if ref is None:
        branch = SYMREF_RE.search(_run_git(["ls-remote", "--symref", "origin", "HEAD"], dest, env))
        ref = branch.group(1) if branch else None
    _run_git(["fetch", "--depth=1", "--end-of-options", "origin", ref or "HEAD"], dest, env)
    _run_git(["checkout", "-q", "FETCH_HEAD"], dest, env)
    commit = _run_git(["rev-parse", "HEAD"], dest, env)
    if not COMMIT_RE.match(commit):
        # A SHA-256 repository (init.defaultObjectFormat): the service records 40-character commits.
        raise invalid_input(_("git gave {output} for the commit, which is not a 40-character commit hash").format(output=commit))
    return commit, ref or commit


def benchmark_dir(checkout: Path, subpath: str, missing: str) -> Path:
    """The benchmark's directory in the checkout. A link there is followed when it is packed, so it
    must stay inside the checkout and out of .git: a repository could otherwise have this computer's
    files uploaded. `missing` is the error when there is no such directory."""
    target = checkout / subpath
    if not target.is_dir():
        raise invalid_input(missing)
    root = checkout.resolve()
    resolved = target.resolve()
    if not resolved.is_relative_to(root) or ".git" in resolved.relative_to(root).parts:
        raise invalid_input(_("{subpath} in the repository links out of it or into .git: name a directory of the repository itself").format(subpath=subpath))
    return target


def _text(path: Path, key: str, value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise invalid_input(_("{path}: {key} must be non-empty text").format(path=path, key=key))
    return value.strip()


def _texts(path: Path, key: str, value: Any) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) and item.strip() for item in value):
        raise invalid_input(_("{path}: {key} must be a list of non-empty texts").format(path=path, key=key))
    return [item.strip() for item in value]


def read_benchmark_toml(target_dir: Path) -> tuple[models.BenchmarkDisplayMetadata | None, str | None, str | None]:
    """Read optional benchmark.toml at target_dir root. Returns (display_metadata, description, default_id).
    The file is the repository's: a key se reads with a value of the wrong kind is an error, not skipped."""
    manifest_file = target_dir / MANIFEST
    if not manifest_file.is_file():
        return None, None, None
    try:
        data = tomllib.loads(manifest_file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise invalid_input(_("{path} cannot be read: {error}").format(path=manifest_file, error=exc)) from exc
    meta: dict[str, Any] = {key: _text(manifest_file, key, data[key]) for key in DISPLAY_META_STR_KEYS if key in data}
    meta |= {key: _texts(manifest_file, key, data[key]) for key in DISPLAY_META_LIST_KEYS if key in data}
    if "homepage" in meta:
        homepage = urlparse(meta["homepage"])
        if homepage.scheme not in ("http", "https") or not homepage.netloc:
            raise invalid_input(_("{path}: homepage must be an http or https URL").format(path=manifest_file))
    description = _text(manifest_file, "description", data["description"]) if "description" in data else None
    bench_id = _text(manifest_file, "id", data["id"]) if "id" in data else None
    return (models.BenchmarkDisplayMetadata.from_dict(meta) if meta else None), description, bench_id

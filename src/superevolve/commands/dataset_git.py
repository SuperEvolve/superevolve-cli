"""Git source parsing, shallow checkout, and optional benchmark.toml reading for se dataset import|sync."""

from __future__ import annotations

import os
import re
import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from ..errors import FAILED, CliError, invalid_input
from ..i18n import _

COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
SSH_GITHUB_RE = re.compile(r"^git@github\.com:([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?$")

DISPLAY_META_STR_KEYS = ("namespace", "title", "title_zh", "domain", "source_label", "license", "homepage")
DISPLAY_META_LIST_KEYS = ("authors", "tags")


@dataclass(frozen=True)
class GitSource:
    repo: str          # Canonical source_repo persisted to backend (e.g. https://github.com/owner/repo)
    clone_url: str     # URL or local path passed to git
    ref: str | None    # Branch, tag, or commit (None -> remote default HEAD)
    subpath: str       # "." or normalized relative path
    default_name: str  # Suggested dataset name when --name is omitted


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


def parse_git_source(
    raw: str,
    *,
    ref_override: str | None = None,
    subpath_override: str | None = None,
) -> GitSource:
    """Parse GitHub HTTPS/tree URL, git@github.com SSH URL, owner/repo slug, or local git path."""
    text = raw.strip()
    if not text:
        raise invalid_input(_("give a Git repository, e.g. https://github.com/owner/repo or owner/repo"))

    ref = ref_override.strip() if ref_override and ref_override.strip() else None
    subpath = _normalize_subpath(subpath_override)

    # Local filesystem repo or file:// URL (useful for local authoring and tests).
    if text.startswith("file://") or text.startswith("/") or text.startswith("./") or text.startswith("../") or Path(text).exists():
        local_path = Path(text.removeprefix("file://")).resolve()
        default_name = _slugify_name(Path(subpath).name if subpath != "." else local_path.name)
        return GitSource(
            repo=text,
            clone_url=str(local_path),
            ref=ref,
            subpath=subpath,
            default_name=default_name,
        )

    ssh_match = SSH_GITHUB_RE.match(text)
    if ssh_match:
        slug = ssh_match.group(1)
        default_name = _slugify_name(Path(subpath).name if subpath != "." else slug.split("/")[-1])
        return GitSource(
            repo=f"https://github.com/{slug}",
            clone_url=text,
            ref=ref,
            subpath=subpath,
            default_name=default_name,
        )

    if SLUG_RE.match(text):
        slug = text.removesuffix(".git")
        default_name = _slugify_name(Path(subpath).name if subpath != "." else slug.split("/")[-1])
        return GitSource(
            repo=f"https://github.com/{slug}",
            clone_url=f"https://github.com/{slug}.git",
            ref=ref,
            subpath=subpath,
            default_name=default_name,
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
        final_ref = ref or url_ref
        final_subpath = _normalize_subpath(subpath_override) if subpath_override is not None else url_subpath
        canonical = f"{parsed.scheme}://{parsed.netloc}/{owner}/{repo_name}"
        clone_url = f"{canonical}.git" if parsed.netloc == "github.com" else canonical
        default_name = _slugify_name(Path(final_subpath).name if final_subpath != "." else repo_name)
        return GitSource(
            repo=canonical,
            clone_url=clone_url,
            ref=final_ref,
            subpath=final_subpath,
            default_name=default_name,
        )

    raise invalid_input(_("{source} is not a repository se can fetch: give a GitHub URL, git@github.com:owner/repo, owner/repo or a local Git path").format(source=raw))


def _run_git(args: list[str], *, cwd: Path | None = None) -> str:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    res = subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", *args],
        cwd=cwd,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    if res.returncode != 0:
        detail = res.stderr.strip() or res.stdout.strip() or f"exit code {res.returncode}"
        raise CliError("git_failed", _("cannot fetch the Git repository: {detail}").format(detail=detail), FAILED)
    return res.stdout.strip()


def shallow_checkout(source: GitSource, dest: Path) -> tuple[str, str]:
    """Shallow-fetch the target ref/commit using local git credentials. Returns (commit_sha, resolved_ref)."""
    dest.mkdir(parents=True, exist_ok=True)
    _run_git(["init", "-q"], cwd=dest)
    _run_git(["remote", "add", "origin", source.clone_url], cwd=dest)
    target_ref = source.ref or "HEAD"
    if source.ref and COMMIT_RE.match(source.ref):
        _run_git(["fetch", "--depth=1", "origin", source.ref], cwd=dest)
        _run_git(["checkout", "-q", "FETCH_HEAD"], cwd=dest)
    elif source.ref:
        _run_git(["fetch", "--depth=1", "origin", source.ref], cwd=dest)
        _run_git(["checkout", "-q", "FETCH_HEAD"], cwd=dest)
    else:
        _run_git(["fetch", "--depth=1", "origin", "HEAD"], cwd=dest)
        _run_git(["checkout", "-q", "FETCH_HEAD"], cwd=dest)
    commit_sha = _run_git(["rev-parse", "HEAD"], cwd=dest)
    if not COMMIT_RE.match(commit_sha):
        raise CliError("git_failed", _("git gave {output} for the commit, which is not a 40-character commit hash").format(output=commit_sha), FAILED)
    return commit_sha, target_ref


def read_benchmark_toml(target_dir: Path) -> tuple[dict[str, Any] | None, str | None, str | None]:
    """Read optional benchmark.toml at target_dir root. Returns (display_metadata, description, default_id)."""
    manifest_file = target_dir / "benchmark.toml"
    if not manifest_file.is_file():
        return None, None, None
    try:
        data = tomllib.loads(manifest_file.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise invalid_input(_("{path} cannot be read: {error}").format(path=manifest_file, error=exc)) from exc
    if not isinstance(data, dict):
        return None, None, None

    meta: dict[str, Any] = {}
    for key in DISPLAY_META_STR_KEYS:
        val = data.get(key)
        if isinstance(val, str) and val.strip():
            meta[key] = val.strip()
    for key in DISPLAY_META_LIST_KEYS:
        val = data.get(key)
        if isinstance(val, list) and all(isinstance(item, str) and item.strip() for item in val):
            meta[key] = [item.strip() for item in val]

    description = data.get("description")
    desc_out = description.strip() if isinstance(description, str) and description.strip() else None
    bench_id = data.get("id")
    id_out = bench_id.strip() if isinstance(bench_id, str) and bench_id.strip() else None
    return (meta or None), desc_out, id_out

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import httpx
import pytest
from se_fake import API, KEY, FakeApi, benchmark, error, se, version
from superevolve.commands.dataset_git import parse_git_source
from superevolve.errors import CliError

TOML = 'id = "sql-opt"\ntitle = "SQL Opt"\ntitle_zh = "SQL 优化"\ndomain = "代码"\nsource_label = "Acme"\ndescription = "SQL tuning"\nauthors = ["alice"]\n'


def _git_env(home: Path) -> dict[str, str]:
    """git as se runs it in these tests: this machine's PATH, a global config of the test's own that
    serves https://github.com/ and git@github.com: from <home>/github, and nothing else of this
    machine's git (its config, or a repository a hook points at)."""
    config = home / "gitconfig"
    if not config.exists():
        mirror = f"file://{home / 'github'}/"
        config.write_text(f'[url "{mirror}"]\n\tinsteadOf = https://github.com/\n\tinsteadOf = git@github.com:\n', encoding="utf-8")
    kept = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    return {**kept, "GIT_CONFIG_GLOBAL": str(config), "GIT_CONFIG_NOSYSTEM": "1", "SE_API": API, "SE_KEY": KEY}


def _commit(repo: Path, home: Path, files: dict[str, str], message: str) -> str:
    env = _git_env(home)
    if not (repo / ".git").exists():
        repo.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q"], cwd=repo, env=env, check=True)
        subprocess.run(["git", "symbolic-ref", "HEAD", "refs/heads/main"], cwd=repo, env=env, check=True)
    for path, content in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(content, encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, env=env, check=True)
    subprocess.run(["git", "-c", "user.email=t@example.com", "-c", "user.name=Test", "commit", "-q", "-m", message], cwd=repo, env=env, check=True)
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, env=env, text=True).strip()


def _task(name: str, prefix: str = "bench") -> dict[str, str]:
    return {f"{prefix}/{name}/task.toml": 'version = "1.0"\n', f"{prefix}/{name}/instruction.md": f"Solve {name}\n", f"{prefix}/{name}/tests/test.sh": "#!/bin/sh\nexit 0\n"}


def _github_repo(home: Path, files: dict[str, str]) -> tuple[Path, str]:
    """acme/sql-bench, served as https://github.com/acme/sql-bench and git@github.com:acme/sql-bench."""
    repo = home / "github" / "acme" / "sql-bench.git"
    return repo, _commit(repo, home, files, "first")


BEGIN_KEYS = {"name", "size", "sha256", "description", "runtime", "version_tag", "commit_sha", "commit_message",
              "source_repo", "source_ref", "source_subpath", "display_metadata", "auto_split"}
DISPLAY_KEYS = {"namespace", "title", "title_zh", "domain", "source_label", "authors", "license", "tags", "homepage"}


class Eval:
    """The eval service's datasets as SuperMono main answers them (super-eval/eval/src/datasets.ts,
    versions.ts, benchmarks.ts): beginDatasetUpload refuses what its strict schema refuses; a package
    whose bytes a version already has is that version, already registered, which keeps the commit and
    source it was registered with; the catalog answers the latest version's source as stored."""

    def __init__(self) -> None:
        self.versions: list[dict[str, Any]] = []
        self.api = FakeApi({
            "POST /v1/datasets/uploads": self.begin,
            "GET /v1/benchmarks": lambda _request: {"benchmarks": [self.entry()] if self.versions else []},
            "GET /v1/datasets/{name}": lambda _request: {"name": "sql-opt", "versions": [self.view(item) for item in self.versions]},
        })

    def begins(self) -> list[dict[str, Any]]:
        return self.api.bodies("POST", "/v1/datasets/uploads")

    def begin(self, request: httpx.Request) -> httpx.Response | dict[str, Any]:
        body = json.loads(request.content)
        refused = self.refusal(body)
        if refused:
            return error(400, "invalid_request", refused)
        same = next((item for item in self.versions if item["sha256"] == body["sha256"]), None)
        if same is not None:
            return {"state": "ready", "already_registered": True, "result": self.view(same)}
        self.versions.append({**body, "number": len(self.versions) + 1})
        return {"upload_id": f"up_{len(self.versions)}", "state": "ready", "already_registered": False, "result": self.view(self.versions[-1])}

    @staticmethod
    def refusal(body: dict[str, Any]) -> str | None:
        if set(body) - BEGIN_KEYS:
            return f"unknown fields {sorted(set(body) - BEGIN_KEYS)}"
        if body.get("commit_sha") is not None and not re.fullmatch(r"[0-9a-f]{40}", body["commit_sha"]):
            return "commit_sha"
        repo, ref, subpath = body.get("source_repo"), body.get("source_ref"), body.get("source_subpath")
        if (repo is None) != (subpath is None) or (ref is not None and repo is None):
            return "source_ref and source_subpath come with source_repo, and source_repo with source_subpath"
        display = body.get("display_metadata") or {}
        homepage = display.get("homepage")
        if set(display) - DISPLAY_KEYS or (homepage is not None and not homepage.startswith(("http://", "https://"))):
            return "display_metadata"
        return None

    def view(self, item: dict[str, Any]) -> dict[str, Any]:
        return version(item["number"], name=item["name"], runtime=item.get("runtime"), description=item.get("description") or "",
                       commit_sha=item.get("commit_sha"), split_source="auto" if item.get("auto_split") else "default")

    def entry(self) -> dict[str, Any]:
        latest = self.versions[-1]
        source = None if latest.get("source_repo") is None else {
            "repo": latest["source_repo"], "ref": latest.get("source_ref"), "commit": latest.get("commit_sha"), "subpath": latest["source_subpath"]}
        return {**benchmark("sql-opt", runtime=latest.get("runtime")), "description": latest.get("description") or "", "version": latest["number"],
                "versions": [item["number"] for item in self.versions], "commit_sha": latest.get("commit_sha"), "source": source,
                "display_metadata": latest.get("display_metadata")}


def test_parse_git_source_variants() -> None:
    s1 = parse_git_source("https://github.com/acme/my-bench/tree/v1.2.0/datasets/sql")
    assert (s1.repo, s1.ref, s1.subpath, s1.default_name) == ("https://github.com/acme/my-bench", "v1.2.0", "datasets/sql", "sql")

    # An SSH address is recorded as given, so sync fetches over SSH again, with the key a private repository needs.
    s2 = parse_git_source("git@github.com:acme/my-bench.git")
    assert (s2.repo, s2.clone_url, s2.default_name) == ("git@github.com:acme/my-bench", "git@github.com:acme/my-bench.git", "my-bench")

    s3 = parse_git_source("acme/my-bench", ref_override="main", subpath_override="sub")
    assert (s3.repo, s3.ref, s3.subpath, s3.default_name) == ("https://github.com/acme/my-bench", "main", "sub", "sub")

    # What sync parses comes from the service: a local path there is refused, never fetched from this computer.
    for recorded in ("/Users/someone/bench", "file:///Users/someone/bench", "~/bench"):
        with pytest.raises(CliError) as refused:
            parse_git_source(recorded)
        assert refused.value.code == "invalid_input"


def test_dataset_import_and_sync_from_github(tmp_path: Path) -> None:
    env = _git_env(tmp_path)
    repo, commit1 = _github_repo(tmp_path, {"bench/benchmark.toml": TOML, **_task("task-001"), "README.md": "hi\n"})
    service = Eval()

    # 1. Import with the settings a sync must keep. No --ref: the default branch's name is recorded, not HEAD.
    r1 = se(["dataset", "import", "acme/sql-bench", "--subpath", "bench", "--runtime", "python-3.12", "--auto-split", "train=0.5,test=0.5",
             "--version", "v1.0.0", "--json"], home=tmp_path, api=service.api, env=env)
    assert r1.code == 0, r1.err
    begin = service.begins()[0]
    assert begin["name"] == "sql-opt"
    assert (begin["source_repo"], begin["source_ref"], begin["source_subpath"], begin["commit_sha"]) == ("https://github.com/acme/sql-bench", "main", "bench", commit1)
    assert (begin["runtime"], begin["auto_split"], begin["description"]) == ("python-3.12", {"ratios": {"train": 0.5, "test": 0.5}}, "SQL tuning")
    assert begin["display_metadata"] == {"title": "SQL Opt", "title_zh": "SQL 优化", "domain": "代码", "source_label": "Acme", "authors": ["alice"]}
    assert r1.json()["source"] == {"repo": "https://github.com/acme/sql-bench", "ref": "main", "commit": commit1, "subpath": "bench"}

    # 2. Upstream has not moved: nothing is fetched beyond the commit, nothing uploaded.
    r2 = se(["dataset", "sync", "sql-opt", "--json"], home=tmp_path, api=service.api, env=env)
    assert r2.code == 0, r2.err
    assert r2.json()["up_to_date"] is True and r2.json()["synced"] is False
    assert se(["dataset", "sync", "sql-opt"], home=tmp_path, api=service.api, env=env).out.strip() == f"Benchmark sql-opt is up to date ({commit1[:12]}); nothing to sync"
    zh = se(["dataset", "sync", "sql-opt"], home=tmp_path, api=service.api, env={**env, "LC_ALL": "zh_CN.UTF-8"})
    assert zh.out.strip() == f"评测集 sql-opt 已是最新（{commit1[:12]}），无需同步"
    assert len(service.begins()) == 1

    # 3. A new commit outside the benchmark's directory. The version was split by ratios the catalog
    # does not answer, so a sync without them is refused rather than split by the default.
    commit2 = _commit(repo, tmp_path, {"README.md": "changed\n"}, "docs")
    r3 = se(["dataset", "sync", "sql-opt", "--json"], home=tmp_path, api=service.api, env=env)
    assert r3.code == 2 and r3.error()["code"] == "usage", r3.err
    assert "--auto-split" in r3.error()["message"]
    assert len(service.begins()) == 1

    # 4. Given the ratios again, the same content is the version already registered: nothing synced.
    r4 = se(["dataset", "sync", "sql-opt", "--auto-split", "train=0.5,test=0.5", "--json"], home=tmp_path, api=service.api, env=env)
    assert r4.code == 0, r4.err
    out4 = r4.json()
    assert (out4["synced"], out4["upload"]["already_registered"], out4["commit"], out4["previous_commit"]) == (False, True, commit2, commit1)
    assert out4["source"]["commit"] == commit1
    plain = se(["dataset", "sync", "sql-opt", "--auto-split", "train=0.5,test=0.5"], home=tmp_path, api=service.api, env=env)
    assert plain.out.splitlines()[0] == "same content as version 1, already registered; no new version:"
    assert len(service.versions) == 1

    # 5. A new task: a new version, registered with the runtime and ratios the benchmark had.
    commit3 = _commit(repo, tmp_path, _task("task-002"), "add task-002")
    r5 = se(["dataset", "sync", "sql-opt", "--auto-split", "train=0.5,test=0.5", "--version", "v1.1.0", "--json"], home=tmp_path, api=service.api, env=env)
    assert r5.code == 0, r5.err
    out5 = r5.json()
    assert (out5["synced"], out5["previous_commit"], out5["commit"]) == (True, commit1, commit3)
    synced = service.begins()[-1]
    assert (synced["commit_sha"], synced["source_ref"], synced["source_subpath"], synced["version_tag"]) == (commit3, "main", "bench", "v1.1.0")
    assert (synced["runtime"], synced["auto_split"], synced["description"]) == ("python-3.12", {"ratios": {"train": 0.5, "test": 0.5}}, "SQL tuning")
    assert len(service.versions) == 2


def test_import_over_ssh_syncs_over_ssh(tmp_path: Path) -> None:
    env = _git_env(tmp_path)
    _repo, commit = _github_repo(tmp_path, {**_task("task-001", "."), "benchmark.toml": 'id = "sql-opt"\n'})
    service = Eval()
    imported = se(["dataset", "import", "git@github.com:acme/sql-bench.git", "--json"], home=tmp_path, api=service.api, env=env)
    assert imported.code == 0, imported.err
    assert (service.begins()[0]["source_repo"], service.begins()[0]["source_subpath"]) == ("git@github.com:acme/sql-bench", ".")
    synced = se(["dataset", "sync", "sql-opt", "--json"], home=tmp_path, api=service.api, env=env)
    assert synced.code == 0, synced.err
    assert synced.json()["up_to_date"] is True and synced.json()["commit"] == commit


def test_import_from_a_local_repository_records_no_source(tmp_path: Path) -> None:
    env = _git_env(tmp_path)
    work = tmp_path / "work"
    commit = _commit(work / "sql-bench", tmp_path, {"benchmark.toml": TOML, **_task("task-001", ".")}, "first")
    service = Eval()
    # The path is the command line's, relative to where se runs.
    r = se(["dataset", "import", "sql-bench", "--json"], home=tmp_path, api=service.api, env=env, cwd=work)
    assert r.code == 0, r.err
    begin = service.begins()[0]
    assert begin["commit_sha"] == commit
    assert not {"source_repo", "source_ref", "source_subpath"} & set(begin)
    assert str(tmp_path) not in service.api.sent[0].content.decode()
    assert (r.json()["source"], r.json()["commit"]) == (None, commit)
    plain = se(["dataset", "import", "./sql-bench"], home=tmp_path, api=service.api, env=env, cwd=work)
    assert "se dataset sync cannot follow it" in plain.out

    refused = se(["dataset", "sync", "sql-opt", "--json"], home=tmp_path, api=service.api, env=env)
    assert refused.code == 2 and refused.error()["code"] == "invalid_input"
    assert "no Git source recorded" in refused.error()["message"]


def test_sync_refuses_a_local_path_recorded_by_another_client(tmp_path: Path) -> None:
    env = _git_env(tmp_path)
    upstream = tmp_path / "upstream"
    _commit(upstream, tmp_path, _task("task-001"), "first")
    entry = {**benchmark("sql-opt"), "source": {"repo": str(upstream), "ref": "main", "commit": "0" * 40, "subpath": "bench"}}
    api = FakeApi({"GET /v1/benchmarks": {"benchmarks": [entry]}})
    r = se(["dataset", "sync", "sql-opt", "--json"], home=tmp_path, api=api, env=env)
    assert r.code == 2 and r.error()["code"] == "invalid_input", r.err
    assert "records a source se cannot fetch" in r.error()["message"]
    assert api.bodies("POST", "/v1/datasets/uploads") == []


@pytest.mark.parametrize(("files", "argv", "says"), [
    ({"bench/benchmark.toml": 'id = "SQL_Opt"\n'}, ["--subpath", "bench"], "SQL_Opt cannot be a benchmark name"),
    ({}, ["--subpath", "nope"], "the repository has no directory nope"),
    ({"bench/benchmark.toml": "id = \n"}, ["--subpath", "bench"], "cannot be read"),
    ({"bench/benchmark.toml": 'authors = "alice"\n'}, ["--subpath", "bench", "--name", "sql-opt"], "authors must be a list of non-empty texts"),
    ({"bench/benchmark.toml": 'title = 3\n'}, ["--subpath", "bench", "--name", "sql-opt"], "title must be non-empty text"),
    ({"bench/benchmark.toml": 'homepage = "javascript:alert(1)"\n'}, ["--subpath", "bench", "--name", "sql-opt"], "homepage must be an http or https URL"),
])
def test_import_refuses_what_it_cannot_register(tmp_path: Path, files: dict[str, str], argv: list[str], says: str) -> None:
    env = _git_env(tmp_path)
    _github_repo(tmp_path, {**_task("task-001"), **files})
    service = Eval()
    r = se(["dataset", "import", "acme/sql-bench", *argv, "--json"], home=tmp_path, api=service.api, env=env)
    assert r.code == 2 and r.error()["code"] == "invalid_input", r.err
    assert says in r.error()["message"]
    assert service.begins() == []


def test_git_failures_are_dependency_failures(tmp_path: Path) -> None:
    env = _git_env(tmp_path)
    _github_repo(tmp_path, _task("task-001"))
    service = Eval()
    for argv in (["acme/missing"], ["acme/sql-bench", "--ref", "no-such-branch"]):
        r = se(["dataset", "import", *argv, "--json"], home=tmp_path, api=service.api, env=env)
        assert r.code == 5 and r.error()["code"] == "git_failed", r.err
    no_git = tmp_path / "empty-bin"
    no_git.mkdir()
    r = se(["dataset", "import", "acme/sql-bench", "--json"], home=tmp_path, api=service.api, env={**env, "PATH": str(no_git)})
    assert r.code == 2 and r.error()["code"] == "git_unavailable", r.err
    assert service.begins() == []


def test_repository_input_cannot_run_commands_or_reach_other_files(tmp_path: Path) -> None:
    env = _git_env(tmp_path)
    repo, _commit1 = _github_repo(tmp_path, {**_task("task-001"), "benchmark.toml": 'id = "sql-opt"\n'})
    service = Eval()

    # A ref is never read as an option of git: --upload-pack would run a command on this computer.
    marker = tmp_path / "ran"
    r = se(["dataset", "import", str(repo), "--ref", f"--upload-pack=touch {marker};", "--json"], home=tmp_path, api=service.api, env=env)
    assert r.code == 5 and r.error()["code"] == "git_failed", r.err
    assert not marker.exists()

    # A repository an inherited GIT_DIR names is not the one git works on.
    other = tmp_path / "other"
    _commit(other, tmp_path, {"x.txt": "x\n"}, "mine")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=other, env=env, text=True)
    r = se(["dataset", "import", "acme/sql-bench", "--json"], home=tmp_path, api=service.api, env={**env, "GIT_DIR": str(other / ".git"), "GIT_WORK_TREE": str(other)})
    assert r.code == 0, r.err
    assert subprocess.check_output(["git", "remote"], cwd=other, env=env, text=True) == ""
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=other, env=env, text=True) == head

    # A benchmark directory that links out of the checkout is refused: it would upload this computer's files.
    outside = tmp_path / "private"
    (outside / "t1").mkdir(parents=True)
    (outside / "t1" / "secret.txt").write_text("not for upload\n")
    (repo / "linked").symlink_to(outside)
    _commit(repo, tmp_path, {}, "link")
    before = len(service.begins())
    r = se(["dataset", "import", "acme/sql-bench", "--subpath", "linked", "--name", "linked", "--json"], home=tmp_path, api=service.api, env=env)
    assert r.code == 2 and r.error()["code"] == "invalid_input", r.err
    assert "links out of it" in r.error()["message"]
    assert len(service.begins()) == before

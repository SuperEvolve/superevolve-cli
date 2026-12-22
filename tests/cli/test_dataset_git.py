from __future__ import annotations

import gzip
import io
import json
import os
import re
import subprocess
import tarfile
from pathlib import Path
from typing import Any

import httpx
import pytest
from se_fake import API, KEY, FakeApi, benchmark, error, se, version
from superevolve.commands.dataset_git import parse_git_source
from superevolve.errors import CliError

TOML = 'id = "sql-opt"\ntitle = "SQL Opt"\ntitle_zh = "SQL 优化"\ndomain = "代码"\nsource_label = "Acme"\ndescription = "SQL tuning"\nauthors = ["alice"]\n'


def _git_env(home: Path, *, https: bool = True) -> dict[str, str]:
    """git as se runs it in these tests: this machine's PATH, a global config of the test's own that
    serves git@github.com: (and https://github.com/ unless `https` is False) from <home>/github, and
    nothing else of this machine's git (its config, or a repository a hook points at)."""
    config = home / ("gitconfig" if https else "gitconfig-ssh-only")
    mirror = f"file://{home / 'github'}/"
    rules = f"\tinsteadOf = git@github.com:\n" + ("\tinsteadOf = https://github.com/\n" if https else "")
    config.write_text(f'[url "{mirror}"]\n{rules}', encoding="utf-8")
    kept = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    return {**kept, "GIT_CONFIG_GLOBAL": str(config), "GIT_CONFIG_NOSYSTEM": "1", "SE_API": API, "SE_KEY": KEY}


def _commit(repo: Path, home: Path, files: dict[str, str], message: str) -> str:
    env = _git_env(home)
    if not (repo / ".git").exists():
        repo.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q"], cwd=repo, env=env, check=True)
        subprocess.run(["git", "symbolic-ref", "HEAD", "refs/heads/trunk"], cwd=repo, env=env, check=True)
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


BEGIN_KEYS = {"name", "size", "sha256", "version", "set_default", "description", "runtime", "commit_sha", "commit_message",
              "source_repo", "source_ref", "source_subpath", "display_metadata", "auto_split"}
DISPLAY_KEYS = {"namespace", "title", "title_zh", "domain", "source_label", "authors", "license", "tags", "homepage"}


class Eval:
    """The eval service's datasets as SuperMono main answers them (super-eval/eval/src/datasets.ts,
    versions.ts, benchmarks.ts): beginDatasetUpload refuses what its strict schema refuses and a tag
    another package has; a package a version already has is that version, already registered, which
    keeps the commit and source it was registered with; the same package under another tag fails as
    dataset_conflict once uploaded; the catalog answers the latest version's source as stored. Each
    package's bytes are kept (`packages`)."""

    def __init__(self) -> None:
        self.versions: list[dict[str, Any]] = []
        self.uploads: dict[str, dict[str, Any]] = {}
        self.packages: list[bytes] = []
        self.api = FakeApi({
            "POST /v1/datasets/uploads": self.begin,
            "PUT /v1/datasets/uploads/{upload_id}/parts/{part}": self.part,
            "POST /v1/datasets/uploads/{upload_id}/complete": self.complete,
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
        tag = body.get("version")
        if not tag:
            return error(400, "invalid_request", "version is required")
        taken = next((item for item in self.versions if item["tag"] == tag), None)
        if taken is not None and taken["sha256"] != body["sha256"]:
            return error(409, "dataset_conflict", f"version {tag} of {body['name']} already exists and is immutable; choose a new version")
        same = next((item for item in self.versions if item["sha256"] == body["sha256"]), None)
        if same is not None and tag == same["tag"]:
            return {"state": "ready", "already_registered": True, "result": self.view(same)}
        upload_id = f"up_{len(self.uploads) + 1}"
        self.uploads[upload_id] = body
        return {"upload_id": upload_id, "name": body["name"], "state": "uploading", "parts": 1, "part_size": 64 << 20, "received": []}

    def part(self, request: httpx.Request) -> dict[str, Any]:
        self.packages.append(request.content)
        return {}

    def complete(self, request: httpx.Request) -> dict[str, Any]:
        body = self.uploads[request.url.path.split("/")[-2]]
        same = next((item for item in self.versions if item["sha256"] == body["sha256"]), None)
        if same is not None:
            return {"state": "failed", "error_code": "dataset_conflict", "error": f"this content already belongs to {same['tag']}; no new version was created"}
        number = len(self.versions) + 1
        self.versions.append({**body, "number": number, "tag": body["version"]})
        return {"state": "ready", "already_registered": False, "result": self.view(self.versions[-1])}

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
        return version(item["number"], name=item["name"], version_tag=item["tag"], runtime=item.get("runtime"), description=item.get("description") or "",
                       commit_sha=item.get("commit_sha"), split_source="auto" if item.get("auto_split") else "default")

    def entry(self) -> dict[str, Any]:
        latest = self.versions[-1]
        source = None if latest.get("source_repo") is None else {
            "repo": latest["source_repo"], "ref": latest.get("source_ref"), "commit": latest.get("commit_sha"), "subpath": latest["source_subpath"]}
        return {**benchmark("sql-opt", runtime=latest.get("runtime")), "description": latest.get("description") or "", "version": latest["number"],
                "versions": [item["number"] for item in self.versions], "commit_sha": latest.get("commit_sha"), "source": source,
                "display_metadata": latest.get("display_metadata")}


def _unpacked(package: bytes) -> tuple[list[str], bytes]:
    """A package's entry names, and all its bytes uncompressed."""
    with tarfile.open(fileobj=io.BytesIO(package), mode="r:gz") as archive:
        names = archive.getnames()
    return names, gzip.decompress(package)


def test_parse_git_source_variants() -> None:
    s1 = parse_git_source("https://github.com/acme/my-bench/tree/v1.2.0/datasets/sql")
    assert (s1.repo, s1.ref, s1.subpath, s1.default_name) == ("https://github.com/acme/my-bench", "v1.2.0", "datasets/sql", "sql")

    # An SSH address is recorded as given, so sync fetches over SSH again, with the key a private repository needs.
    s2 = parse_git_source("git@github.com:acme/my-bench.git")
    assert (s2.repo, s2.clone_url, s2.default_name) == ("git@github.com:acme/my-bench", "git@github.com:acme/my-bench.git", "my-bench")

    s3 = parse_git_source("acme/my-bench", ref_override="main", subpath_override="sub")
    assert (s3.repo, s3.ref, s3.subpath, s3.default_name) == ("https://github.com/acme/my-bench", "main", "sub", "sub")

    # Another host's address is the repository's, whole: a GitLab subgroup is not cut to two parts.
    s4 = parse_git_source("https://gitlab.com/group/subgroup/repo.git")
    assert (s4.repo, s4.clone_url, s4.ref, s4.subpath, s4.default_name) == (
        "https://gitlab.com/group/subgroup/repo.git", "https://gitlab.com/group/subgroup/repo.git", None, ".", "repo")

    def refused(raw: str) -> str:
        with pytest.raises(CliError) as caught:
            parse_git_source(raw)
        assert caught.value.code == "invalid_input"
        return caught.value.message

    # What sync parses comes from the service: a local path there is refused, never fetched from this computer.
    for recorded in ("/Users/someone/bench", "file:///Users/someone/bench", "~/bench"):
        refused(recorded)
    # A token in the address would be recorded for every member to read, and printed: refused without echoing it.
    for address in ("https://x-access-token:ghp_SECRET@github.com/acme/bench", "https://oauth2:glpat-SECRET@gitlab.com/g/r", "ssh://git:SECRET@host/g/r"):
        assert "SECRET" not in refused(address)
    assert "without encryption" in refused("http://example.com/acme/bench")
    assert "only /tree/<ref>/<subpath>" in refused("https://github.com/acme/bench/blob/main/README.md")


def test_dataset_import_and_sync_from_github(tmp_path: Path) -> None:
    env = _git_env(tmp_path)
    repo, commit1 = _github_repo(tmp_path, {"bench/benchmark.toml": TOML, **_task("task-001"), "README.md": "hi\n"})
    service = Eval()

    # 1. Import with the settings a sync must keep. No --ref: the default branch's name is recorded, not HEAD.
    r1 = se(["benchmark", "import", "acme/sql-bench", "--subpath", "bench", "--runtime", "python-3.12", "--auto-split", "train=0.5,test=0.5",
             "--version", "v1.0.0", "--json"], home=tmp_path, api=service.api, env=env)
    assert r1.code == 0, r1.err
    begin = service.begins()[0]
    assert begin["name"] == "sql-opt"
    assert (begin["source_repo"], begin["source_ref"], begin["source_subpath"], begin["commit_sha"]) == ("https://github.com/acme/sql-bench", "trunk", "bench", commit1)
    assert (begin["runtime"], begin["auto_split"], begin["description"]) == ("python-3.12", {"ratios": {"train": 0.5, "test": 0.5}}, "SQL tuning")
    assert begin["display_metadata"] == {"title": "SQL Opt", "title_zh": "SQL 优化", "domain": "代码", "source_label": "Acme", "authors": ["alice"]}
    assert r1.json()["source"] == {"repo": "https://github.com/acme/sql-bench", "ref": "trunk", "commit": commit1, "subpath": "bench"}
    names, _content = _unpacked(service.packages[0])
    assert sorted(names) == ["benchmark.toml", "task-001", "task-001/instruction.md", "task-001/task.toml", "task-001/tests", "task-001/tests/test.sh"]

    # 2. Upstream has not moved: nothing is fetched beyond the commit, nothing uploaded.
    r2 = se(["benchmark", "sync", "sql-opt", "--version", "v1.0.1", "--json"], home=tmp_path, api=service.api, env=env)
    assert r2.code == 0, r2.err
    assert r2.json()["up_to_date"] is True and r2.json()["synced"] is False
    assert se(["benchmark", "sync", "sql-opt", "--version", "v1.0.1"], home=tmp_path, api=service.api, env=env).out.strip() == f"Benchmark sql-opt is up to date ({commit1[:12]}); nothing to sync"
    zh = se(["benchmark", "sync", "sql-opt", "--version", "v1.0.1"], home=tmp_path, api=service.api, env={**env, "LC_ALL": "zh_CN.UTF-8"})
    assert zh.out.strip() == f"评测集 sql-opt 已是最新（{commit1[:12]}），无需同步"
    assert len(service.begins()) == 1

    # 3. A new commit outside the benchmark's directory. The version was split by ratios the catalog
    # does not answer, so a sync without them is refused rather than split by the default.
    commit2 = _commit(repo, tmp_path, {"README.md": "changed\n"}, "docs")
    r3 = se(["benchmark", "sync", "sql-opt", "--version", "v1.0.1", "--json"], home=tmp_path, api=service.api, env=env)
    assert r3.code == 2 and r3.error()["code"] == "usage", r3.err
    assert "--auto-split" in r3.error()["message"]
    assert len(service.begins()) == 1

    # 4. Given the ratios again with the same version, the same content is already registered: nothing synced.
    r4 = se(["benchmark", "sync", "sql-opt", "--version", "v1.0.0", "--auto-split", "train=0.5,test=0.5", "--json"], home=tmp_path, api=service.api, env=env)
    assert r4.code == 0, r4.err
    out4 = r4.json()
    assert (out4["synced"], out4["upload"]["already_registered"], out4["commit"], out4["previous_commit"]) == (False, True, commit2, commit1)
    assert out4["source"]["commit"] == commit1
    plain = se(["benchmark", "sync", "sql-opt", "--version", "v1.0.0", "--auto-split", "train=0.5,test=0.5"], home=tmp_path, api=service.api, env=env)
    assert plain.out.splitlines()[0] == "same content as version v1.0.0, already registered; no new version:"
    # Under a new version the same content is refused; the hint for a pulled directory is not given.
    tagged = se(["benchmark", "sync", "sql-opt", "--auto-split", "train=0.5,test=0.5", "--version", "v1.0.1"], home=tmp_path, api=service.api, env=env)
    assert tagged.code == 1
    assert tagged.out.splitlines() == ["sql-opt was not registered: this content already belongs to v1.0.0; no new version was created (dataset_conflict)"]
    assert len(service.versions) == 1

    # 5. A new task: a new version, registered with the runtime and ratios the benchmark had.
    commit3 = _commit(repo, tmp_path, _task("task-002"), "add task-002")
    r5 = se(["benchmark", "sync", "sql-opt", "--auto-split", "train=0.5,test=0.5", "--version", "v1.1.0", "--json"], home=tmp_path, api=service.api, env=env)
    assert r5.code == 0, r5.err
    out5 = r5.json()
    assert (out5["synced"], out5["previous_commit"], out5["commit"]) == (True, commit1, commit3)
    synced = service.begins()[-1]
    assert (synced["commit_sha"], synced["source_ref"], synced["source_subpath"], synced["version"]) == (commit3, "trunk", "bench", "v1.1.0")
    assert (synced["runtime"], synced["auto_split"], synced["description"]) == ("python-3.12", {"ratios": {"train": 0.5, "test": 0.5}}, "SQL tuning")
    assert len(service.versions) == 2


def test_import_over_ssh_syncs_over_ssh(tmp_path: Path) -> None:
    # Only the SSH address reaches the repository here: a sync that fetched over https would fail.
    env = _git_env(tmp_path, https=False)
    repo, _commit1 = _github_repo(tmp_path, {**_task("task-001", "."), "benchmark.toml": 'id = "sql-opt"\n'})
    service = Eval()
    imported = se(["benchmark", "import", "git@github.com:acme/sql-bench.git", "--version", "0.1.0", "--description", "Custom bench", "--json"], home=tmp_path, api=service.api, env=env)
    assert imported.code == 0, imported.err
    assert (service.begins()[0]["source_repo"], service.begins()[0]["source_subpath"]) == ("git@github.com:acme/sql-bench", ".")

    # Split by the default: a sync needs no ratios. The description given at import carries over.
    commit2 = _commit(repo, tmp_path, _task("task-002", "."), "add task-002")
    synced = se(["benchmark", "sync", "sql-opt", "--version", "0.2.0", "--json"], home=tmp_path, api=service.api, env=env)
    assert synced.code == 0, synced.err
    assert (synced.json()["synced"], synced.json()["commit"]) == (True, commit2)
    begin = service.begins()[-1]
    assert (begin["source_repo"], begin["commit_sha"], begin["description"]) == ("git@github.com:acme/sql-bench", commit2, "Custom bench")
    assert "auto_split" not in begin and "runtime" not in begin


def test_import_from_a_local_repository_records_no_source(tmp_path: Path) -> None:
    env = _git_env(tmp_path)
    work = tmp_path / "work"
    commit = _commit(work / "sql-bench", tmp_path, {"benchmark.toml": TOML, **_task("task-001", ".")}, "first")
    service = Eval()
    # The path is the command line's, relative to where se runs.
    r = se(["benchmark", "import", "sql-bench", "--version", "0.1.0", "--json"], home=tmp_path, api=service.api, env=env, cwd=work)
    assert r.code == 0, r.err
    begin = service.begins()[0]
    assert begin["commit_sha"] == commit
    assert not {"source_repo", "source_ref", "source_subpath"} & set(begin)
    names, content = _unpacked(service.packages[0])
    assert not any(".git" in Path(name.casefold()).parts for name in names)
    assert str(tmp_path).encode() not in content and str(tmp_path).encode() not in service.api.sent[0].content
    assert (r.json()["source"], r.json()["commit"]) == (None, commit)
    plain = se(["benchmark", "import", "./sql-bench", "--version", "0.1.0"], home=tmp_path, api=service.api, env=env, cwd=work)
    assert "se benchmark sync cannot follow it" in plain.out

    refused = se(["benchmark", "sync", "sql-opt", "--version", "0.2.0", "--json"], home=tmp_path, api=service.api, env=env)
    assert refused.code == 2 and refused.error()["code"] == "invalid_input"
    assert "no Git source recorded" in refused.error()["message"]


def test_sync_refuses_a_local_path_recorded_by_another_client(tmp_path: Path) -> None:
    env = _git_env(tmp_path)
    upstream = tmp_path / "upstream"
    _commit(upstream, tmp_path, _task("task-001"), "first")
    entry = {**benchmark("sql-opt"), "source": {"repo": str(upstream), "ref": "trunk", "commit": "0" * 40, "subpath": "bench"}}
    api = FakeApi({"GET /v1/benchmarks": {"benchmarks": [entry]}})
    r = se(["benchmark", "sync", "sql-opt", "--version", "0.2.0", "--json"], home=tmp_path, api=api, env=env)
    assert r.code == 2 and r.error()["code"] == "invalid_input", r.err
    assert "records a source se cannot fetch" in r.error()["message"]
    assert api.bodies("POST", "/v1/datasets/uploads") == []

    # A source the contract does not describe is the service's fault, not the command line's.
    odd = FakeApi({"GET /v1/benchmarks": {"benchmarks": [{**benchmark("sql-opt"), "source": {"repo": "acme/sql-bench"}}]}})
    r = se(["benchmark", "sync", "sql-opt", "--version", "0.2.0", "--json"], home=tmp_path, api=odd, env=env)
    assert r.code == 5 and r.error()["code"] == "invalid_answer", r.err


def test_a_branch_is_fetched_as_the_branch_when_a_tag_has_its_name(tmp_path: Path) -> None:
    env = _git_env(tmp_path)
    repo, tagged = _github_repo(tmp_path, _task("task-001", "."))
    subprocess.run(["git", "tag", "trunk"], cwd=repo, env=env, check=True)
    head = _commit(repo, tmp_path, _task("task-002", "."), "add task-002")
    service = Eval()
    for argv in ([], ["--ref", "trunk"]):
        r = se(["benchmark", "import", "acme/sql-bench", "--name", "sql-opt", "--version", "0.1.0", *argv, "--json"], home=tmp_path, api=service.api, env=env)
        assert r.code == 0, r.err
        assert (r.json()["commit"], r.json()["source"]["ref"]) == (head, "trunk"), tagged


@pytest.mark.parametrize(("files", "argv", "says"), [
    ({"bench/benchmark.toml": 'id = "SQL_Opt"\n'}, ["--subpath", "bench"], "SQL_Opt cannot be a benchmark name"),
    ({}, ["--subpath", "nope"], "the repository has no directory nope"),
    ({}, ["--ref", "no-such-branch"], "has no branch or tag named no-such-branch"),
    ({"bench/benchmark.toml": "id = \n"}, ["--subpath", "bench"], "cannot be read"),
    ({"bench/benchmark.toml": 'authors = "alice"\n'}, ["--subpath", "bench", "--name", "sql-opt"], "authors must be a list of non-empty texts"),
    ({"bench/benchmark.toml": 'title = 3\n'}, ["--subpath", "bench", "--name", "sql-opt"], "title must be non-empty text"),
    ({"bench/benchmark.toml": 'homepage = "javascript:alert(1)"\n'}, ["--subpath", "bench", "--name", "sql-opt"], "homepage must be an http or https URL"),
])
def test_import_refuses_what_it_cannot_register(tmp_path: Path, files: dict[str, str], argv: list[str], says: str) -> None:
    env = _git_env(tmp_path)
    _github_repo(tmp_path, {**_task("task-001"), **files})
    service = Eval()
    r = se(["benchmark", "import", "acme/sql-bench", "--version", "0.1.0", *argv, "--json"], home=tmp_path, api=service.api, env=env)
    assert r.code == 2 and r.error()["code"] == "invalid_input", r.err
    assert says in r.error()["message"]
    assert service.begins() == []


def test_git_failures(tmp_path: Path) -> None:
    env = _git_env(tmp_path)
    _github_repo(tmp_path, _task("task-001"))
    service = Eval()
    # A remote that does not serve the repository: a dependency that failed.
    r = se(["benchmark", "import", "acme/missing", "--version", "0.1.0", "--json"], home=tmp_path, api=service.api, env=env)
    assert r.code == 5 and r.error()["code"] == "git_failed", r.err
    # A local directory that is not a repository: the command line is wrong.
    (tmp_path / "plain").mkdir()
    r = se(["benchmark", "import", "./plain", "--version", "0.1.0", "--json"], home=tmp_path, api=service.api, env=env)
    assert r.code == 2 and r.error()["code"] == "git_failed", r.err
    no_git = tmp_path / "empty-bin"
    no_git.mkdir()
    r = se(["benchmark", "import", "acme/sql-bench", "--version", "0.1.0", "--json"], home=tmp_path, api=service.api, env={**env, "PATH": str(no_git)})
    assert r.code == 2 and r.error()["code"] == "git_unavailable", r.err
    assert service.begins() == []


def test_repository_input_cannot_run_commands_or_reach_other_files(tmp_path: Path) -> None:
    env = _git_env(tmp_path)
    repo, _commit1 = _github_repo(tmp_path, {**_task("task-001"), "benchmark.toml": 'id = "sql-opt"\n'})
    service = Eval()

    # A ref is never read as an option of git: --upload-pack would run a command on this computer.
    marker = tmp_path / "ran"
    r = se(["benchmark", "import", str(repo), "--version", "0.1.0", "--ref", f"--upload-pack=touch {marker};", "--json"], home=tmp_path, api=service.api, env=env)
    assert r.code == 2 and r.error()["code"] == "invalid_input", r.err
    assert not marker.exists()

    # A repository an inherited GIT_DIR names is not the one git works on.
    other = tmp_path / "other"
    _commit(other, tmp_path, {"x.txt": "x\n"}, "mine")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=other, env=env, text=True)
    r = se(["benchmark", "import", "acme/sql-bench", "--version", "0.1.0", "--json"], home=tmp_path, api=service.api, env={**env, "GIT_DIR": str(other / ".git"), "GIT_WORK_TREE": str(other)})
    assert r.code == 0, r.err
    assert subprocess.check_output(["git", "remote"], cwd=other, env=env, text=True) == ""
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=other, env=env, text=True) == head

    # A benchmark directory that links out of the checkout, or into .git under any case, is refused:
    # it would upload this computer's files, or the checkout's git metadata.
    outside = tmp_path / "private"
    (outside / "t1").mkdir(parents=True)
    (outside / "t1" / "secret.txt").write_text("not for upload\n")
    (repo / "linked").symlink_to(outside)
    (repo / "meta").symlink_to(".GIT")
    _commit(repo, tmp_path, {}, "links")
    before = len(service.begins())
    for subpath in ("linked", ".git/refs", "meta", ".GIT"):
        r = se(["benchmark", "import", "acme/sql-bench", "--version", "0.1.0", "--subpath", subpath, "--name", "linked", "--json"], home=tmp_path, api=service.api, env=env)
        assert r.code == 2 and r.error()["code"] == "invalid_input", (subpath, r.err)
        # .GIT is .git only where names ignore case (macOS); elsewhere it is no directory at all.
        if subpath in ("linked", ".git/refs") or (repo / ".GIT").is_dir():
            assert "links out of it or into .git" in r.error()["message"], subpath
    assert len(service.begins()) == before


def test_acceptance_cannot_enter_via_import_or_sync(tmp_path: Path) -> None:
    env = _git_env(tmp_path)
    repo, _ = _github_repo(tmp_path, {"bench/benchmark.toml": TOML, **_task("task-001")})
    service = Eval()
    args = ["benchmark", "import", "acme/sql-bench", "--subpath", "bench", "--version", "0.1.0"]
    assert se(args, home=tmp_path, api=service.api, env=env).code == 0
    _commit(repo, tmp_path, {".se-acceptance": "local only"}, "acceptance")
    for action in (args, ["benchmark", "sync", "sql-opt", "--version", "0.2.0"]):
        result = se(action, home=tmp_path, api=service.api, env=env)
        assert result.code != 0 and "Internal acceptance" in result.err
    assert len(service.begins()) == 1

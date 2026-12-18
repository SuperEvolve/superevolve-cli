from __future__ import annotations

import json
import subprocess
from pathlib import Path

from se_fake import API, KEY, FakeApi, se, version
from superevolve.commands.dataset_git import parse_git_source


def _init_git_bench(repo_dir: Path, task_name: str = "task-001") -> str:
    bench_dir = repo_dir / "bench"
    task = bench_dir / task_name
    (task / "tests").mkdir(parents=True, exist_ok=True)
    (bench_dir / "benchmark.toml").write_text(
        'id = "sql-opt"\ntitle = "SQL Opt"\ntitle_zh = "SQL 优化"\ndomain = "代码"\nsource_label = "Acme"\ndescription = "SQL tuning"\nauthors = ["alice"]\n',
        encoding="utf-8",
    )
    (task / "task.toml").write_text('version = "1.0"\n', encoding="utf-8")
    (task / "instruction.md").write_text(f"Solve {task_name}\n", encoding="utf-8")
    (task / "tests" / "test.sh").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    if not (repo_dir / ".git").exists():
        subprocess.run(["git", "init", "-q"], cwd=repo_dir, check=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_dir, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=repo_dir, check=True)
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-q", "-m", f"add {task_name}"], cwd=repo_dir, check=True)
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo_dir, text=True).strip()


def test_parse_git_source_variants() -> None:
    s1 = parse_git_source("https://github.com/acme/my-bench/tree/v1.2.0/datasets/sql")
    assert s1.repo == "https://github.com/acme/my-bench"
    assert s1.ref == "v1.2.0"
    assert s1.subpath == "datasets/sql"
    assert s1.default_name == "sql"

    s2 = parse_git_source("git@github.com:acme/my-bench.git")
    assert s2.repo == "https://github.com/acme/my-bench"
    assert s2.clone_url == "git@github.com:acme/my-bench.git"
    assert s2.default_name == "my-bench"

    s3 = parse_git_source("acme/my-bench", ref_override="main", subpath_override="sub")
    assert s3.repo == "https://github.com/acme/my-bench"
    assert s3.ref == "main"
    assert s3.subpath == "sub"
    assert s3.default_name == "sub"


def test_dataset_import_and_sync_e2e(tmp_path: Path) -> None:
    repo_dir = tmp_path / "upstream"
    commit1 = _init_git_bench(repo_dir, "task-001")

    seen_begins: list[dict] = []
    current_source: dict[str, object] = {}

    def on_upload(request):
        body = json.loads(request.content.decode())
        seen_begins.append(body)
        current_source.clear()
        current_source.update({
            "repo": body["source_repo"],
            "ref": body["source_ref"],
            "commit": body["commit_sha"],
            "subpath": body["source_subpath"],
        })
        return {
            "upload_id": "up_1",
            "state": "ready",
            "already_registered": False,
            "result": version(name=body["name"], version=len(seen_begins)),
        }

    def on_benchmarks(_request):
        return {
            "benchmarks": [{
                "name": "sql-opt",
                "owner": "acct_1",
                "workspace_id": "ws_1",
                "description": "SQL tuning",
                "version": len(seen_begins),
                "version_id": "bnv_" + "a" * 31 + str(len(seen_begins)),
                "versions": list(range(1, len(seen_begins) + 1)),
                "holdout": [],
                "runtime": None,
                "updated_at": "2026-12-18T00:00:00Z",
                "splits": {"train": {"count": len(seen_begins)}},
                "source": current_source,
            }],
        }

    api = FakeApi({
        "POST /v1/datasets/uploads": on_upload,
        "GET /v1/benchmarks": on_benchmarks,
    })

    # 1. Import from local git repo with subpath & benchmark.toml
    r1 = se(["dataset", "import", str(repo_dir), "--subpath", "bench", "--version", "v1.0.0", "--json"], home=tmp_path, api=api)
    assert r1.code == 0, r1.err
    out1 = json.loads(r1.out)
    assert out1["source"]["commit"] == commit1
    assert seen_begins[0]["name"] == "sql-opt"
    assert seen_begins[0]["commit_sha"] == commit1
    assert seen_begins[0]["source_subpath"] == "bench"
    assert seen_begins[0]["display_metadata"]["title_zh"] == "SQL 优化"
    assert seen_begins[0]["display_metadata"]["domain"] == "代码"

    # 2. Sync with no new commit -> up_to_date, no new upload
    r2 = se(["dataset", "sync", "sql-opt", "--json"], home=tmp_path, api=api)
    assert r2.code == 0, r2.err
    out2 = json.loads(r2.out)
    assert out2["up_to_date"] is True
    assert len(seen_begins) == 1
    # The same answer for a person, in English and in Chinese.
    up_to_date = se(["dataset", "sync", "sql-opt"], home=tmp_path, api=api)
    assert up_to_date.out.strip() == f"Benchmark sql-opt is up to date ({commit1[:12]}); nothing to sync"
    zh = se(["dataset", "sync", "sql-opt"], home=tmp_path, api=api, env={"SE_API": API, "SE_KEY": KEY, "LC_ALL": "zh_CN.UTF-8"})
    assert zh.out.strip() == f"评测集 sql-opt 已是最新（{commit1[:12]}），无需同步"
    assert len(seen_begins) == 1

    # 3. Add a new commit upstream -> sync uploads v2
    commit2 = _init_git_bench(repo_dir, "task-002")
    r3 = se(["dataset", "sync", "sql-opt", "--version", "v1.1.0", "--json"], home=tmp_path, api=api)
    assert r3.code == 0, r3.err
    out3 = json.loads(r3.out)
    assert out3["synced"] is True
    assert out3["previous_commit"] == commit1
    assert out3["commit"] == commit2
    assert len(seen_begins) == 2
    assert seen_begins[1]["commit_sha"] == commit2

"""Tests for cloud-backed `se benchmark push/versions/diff/checks`."""

from __future__ import annotations

import io
import tarfile
from pathlib import Path

import pytest
from se_fake import FakeApi, se


def _make_task_dir(root: Path, task_id: str = "smoke-1") -> Path:
    tdir = root / task_id
    (tdir / "environment").mkdir(parents=True, exist_ok=True)
    (tdir / "solution").mkdir(parents=True, exist_ok=True)
    (tdir / "tests").mkdir(parents=True, exist_ok=True)
    (tdir / "task.toml").write_text(
        'version = "1.0"\n[metadata]\nlanguage = "zh"\nsummary = "冒烟题"\n'
        'task_description = "描述"\nscoring_criteria = "标准"\n',
        encoding="utf-8",
    )
    (tdir / "instruction.md").write_text("输出 hello\n", encoding="utf-8")
    (tdir / "environment" / "Dockerfile").write_text("FROM python:3.12-slim\nWORKDIR /app\n", encoding="utf-8")
    (tdir / "solution" / "solve.sh").write_text("#!/usr/bin/env bash\necho hello > /app/out.txt\n", encoding="utf-8")
    (tdir / "tests" / "test.sh").write_text("#!/usr/bin/env bash\necho 1 > /logs/verifier/reward.txt\n", encoding="utf-8")
    return root


def _version_body(num: int, tag: str) -> dict:
    return {
        "workspace_id": "ws_test",
        "name": "smoke-bench",
        "version": num,
        "version_tag": tag,
        "version_id": f"bnv_{num:032x}",
        "commit_sha": "a" * 40,
        "commit_message": "smoke v0.1",
        "parent_version_id": None,
        "verified": False,
        "verified_at": None,
        "sha256": "0" * 64,
        "size": 123,
        "tasks": 1,
        "splits": {"train": 1},
        "holdout": [],
        "description": "",
        "runtime": None,
        "created_at": "2026-12-16T00:00:00Z",
        "stored": "tos",
        "split_source": "default",
    }


@pytest.mark.parametrize("existing_repo", [False, True])
def test_benchmark_push_preserves_local_history(tmp_path: Path, existing_repo: bool) -> None:
    bench_dir = _make_task_dir(tmp_path / "smoke-bench")
    (bench_dir / "benchmark.toml").write_text('title_zh = "客服能正确处理退款吗？"\n')
    if existing_repo:
        (bench_dir / ".git").mkdir()
        (bench_dir / ".git" / "HEAD").write_text("ref: refs/heads/private")
        (bench_dir / "smoke-1" / ".git").write_text("gitdir: /private/worktree")
    before = {p.relative_to(bench_dir): p.read_bytes() for p in bench_dir.rglob("*") if p.is_file()}
    api = FakeApi(
        {
            "POST /v1/datasets/uploads": {"upload_id": "up_1", "name": "smoke-bench", "size": 100, "sha256": "0" * 64, "part_size": 1000000, "parts": 1, "state": "uploading", "received": []},
            "PUT /v1/datasets/uploads/up_1/parts/1": {"part": 1, "received": True},
            "POST /v1/datasets/uploads/up_1/complete": {"upload_id": "up_1", "name": "smoke-bench", "size": 100, "sha256": "0" * 64, "part_size": 1000000, "parts": 1, "state": "processing", "received": [1]},
            "GET /v1/datasets/uploads/up_1": {"upload_id": "up_1", "name": "smoke-bench", "size": 100, "sha256": "0" * 64, "part_size": 1000000, "parts": 1, "state": "ready", "received": [1], "result": _version_body(1, "v0.1")},
        }
    )
    ran = se(
        ["benchmark", "push", str(bench_dir), "--name", "smoke-bench", "--version", "0.1.0", "--default", "-m", "smoke 0.1.0", "--json"],
        home=tmp_path,
        api=api,
    )
    assert ran.code == 0, ran.err
    begin = api.bodies("POST", "/v1/datasets/uploads")[0]
    assert begin["display_metadata"]["title_zh"] == "客服能正确处理退款吗？"
    assert begin["version"] == "0.1.0"
    assert begin["set_default"] is True
    assert "version_tag" not in begin
    assert begin["commit_message"] == "smoke 0.1.0"
    assert "skip_sandbox_check" not in begin
    assert "commit_sha" not in begin
    assert {p.relative_to(bench_dir): p.read_bytes() for p in bench_dir.rglob("*") if p.is_file()} == before
    assert not any("git-bundle" in r.url.path for r in api.sent)
    part = next(r.content for r in api.sent if r.url.path.endswith("/parts/1"))
    with tarfile.open(fileobj=io.BytesIO(part), mode="r:gz") as uploaded:
        assert "smoke-1/instruction.md" in uploaded.getnames()
        assert all(".git" not in Path(name).parts for name in uploaded.getnames())


def test_benchmark_push_requires_version(tmp_path: Path) -> None:
    bench_dir = _make_task_dir(tmp_path / "smoke-bench")
    ran = se(["benchmark", "push", str(bench_dir), "--name", "smoke-bench"], home=tmp_path, api=FakeApi({}))
    assert ran.code == 2


def test_benchmark_default_switches_default_version(tmp_path: Path) -> None:
    api = FakeApi(
        {
            "PUT /v1/benchmarks/smoke-bench/default": {
                "name": "smoke-bench",
                "default_version": "0.2.0",
                "version": 2,
                "version_tag": "0.2.0",
                "version_id": "bnv_" + "0" * 31 + "2",
                "is_default": True,
            }
        }
    )
    ran = se(["benchmark", "default", "smoke-bench", "0.2.0", "--json"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    assert ran.json()["default_version"] == "0.2.0"
    assert api.bodies("PUT", "/v1/benchmarks/smoke-bench/default") == [{"version": "0.2.0"}]


def test_benchmark_versions_diff_and_checks_render_human_friendly_labels(tmp_path: Path) -> None:
    api = FakeApi(
        {
            "GET /v1/benchmarks/smoke-bench/versions": {
                "benchmark": "smoke-bench",
                "owner": "workspace",
                "default_version": "0.2.0",
                "versions": [
                    {
                        "version": 2, "version_tag": "0.2.0", "is_default": True, "version_id": "bnv_" + "0" * 31 + "2",
                        "commit_sha": "b" * 40, "commit_message": "扩题到 2 道", "parent_version_id": "bnv_" + "0" * 31 + "1",
                        "parent_version_tag": "0.1.0", "task_count": 2, "splits": {"train": 2}, "holdout": [],
                        "description": "", "runtime": None, "verified": True, "verified_at": "2026-12-16T01:00:00Z",
                        "gates": {}, "created_at": "2026-12-16T01:00:00Z",
                    }
                ],
            },
            "GET /v1/benchmarks/smoke-bench/diff": {
                "benchmark": "smoke-bench",
                "from": {"version": 1, "version_tag": "0.1.0", "version_id": "bnv_" + "0" * 31 + "1", "commit_sha": "a" * 40, "commit_message": "smoke"},
                "to": {"version": 2, "version_tag": "0.2.0", "version_id": "bnv_" + "0" * 31 + "2", "commit_sha": "b" * 40, "commit_message": "扩题"},
                "summary": {"added": 1, "removed": 0, "modified": 1, "unchanged": 0},
                "truncated_tasks": False,
                "tasks": [{"task_id": "smoke-1", "split": "train", "status": "modified", "title": "冒烟题", "additions": 3, "deletions": 1, "files": [{"path": "instruction.md", "status": "modified", "binary": False, "truncated": False, "additions": 3, "deletions": 1, "lines": []}]}],
            },
            "GET /v1/benchmarks/smoke-bench/versions/0.2.0/checks": {
                "benchmark": "smoke-bench", "version": 2, "version_tag": "0.2.0", "is_default": True, "version_id": "bnv_" + "0" * 31 + "2",
                "commit_sha": "b" * 40, "commit_message": "扩题", "verified": True, "verified_at": "2026-12-16T01:00:00Z",
                "gates": {
                    "static": {"state": "passed", "passed": 2, "failed": 0, "running": 0, "error": 0, "pending": 0, "total": 2},
                    "sandbox": {"state": "passed", "passed": 2, "failed": 0, "running": 0, "error": 0, "pending": 0, "total": 2},
                    "rollout": {"state": "passed", "passed": 2, "failed": 0, "running": 0, "error": 0, "pending": 0, "total": 2},
                    "agent": {"state": "passed", "passed": 2, "failed": 0, "running": 0, "error": 0, "pending": 0, "total": 2},
                },
                "rollout_means": {"target": 0.65, "strong": 0.90, "weak": 0.40},
                "tasks": [
                    {
                        "task_id": "smoke-1", "split": "train", "title": "冒烟题", "summary": "概要",
                        "checks": {
                            "static": {"status": "passed", "reused_from": None, "check_id": None, "rollout_id": None, "summary": {}, "updated_at": None},
                            "sandbox": {"status": "passed", "reused_from": "0.1.0", "check_id": "chk-1", "rollout_id": None, "summary": {}, "updated_at": None},
                            "rollout": {"status": "passed", "reused_from": None, "check_id": None, "rollout_id": "rol-1", "summary": {"target_score": 0.65, "strong_score": 0.9, "weak_score": 0.4}, "updated_at": None},
                            "agent": {"status": "passed", "reused_from": None, "check_id": None, "rollout_id": None, "summary": {}, "updated_at": None},
                        },
                    }
                ],
            },
        }
    )
    r_ver = se(["benchmark", "versions", "smoke-bench"], home=tmp_path, api=api)
    assert r_ver.code == 0 and "0.2.0 *" in r_ver.out and "every task passed" in r_ver.out

    r_diff = se(["benchmark", "diff", "smoke-bench", "0.1.0", "0.2.0"], home=tmp_path, api=api)
    assert r_diff.code == 0 and "0.1.0 → 0.2.0" in r_diff.out and "1 added" in r_diff.out

    r_chk = se(["benchmark", "checks", "smoke-bench@0.2.0"], home=tmp_path, api=api)
    assert r_chk.code == 0
    for label in ("Format", "Runs in sandbox", "Model trials", "AI review", "reused"):
        assert label in r_chk.out

def test_internal_acceptance_stays_local(tmp_path):
    root = _make_task_dir(tmp_path / "acceptance")
    (root / ".se-acceptance").touch()
    for path in (root, root / "smoke-1"):
        for args in (["benchmark", "push", str(path), "--version", "0.1.0", "--json"], ["benchmark", "check", str(path), "--json"]):
            result = se(args, home=tmp_path, api=FakeApi({}))
            assert result.code != 0 and "Internal acceptance" in result.err

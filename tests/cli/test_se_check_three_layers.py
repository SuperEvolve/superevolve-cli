"""Tests for the three-layer check CLI: `se benchmark check static|sandbox|agent`."""

from __future__ import annotations

import io
import tarfile
from pathlib import Path

import httpx
import pytest
from se_fake import FakeApi, benchmark_dir, eval_run, se


def _make_clean_task(task_dir: Path, *, reward_type: str = "continuous") -> Path:
    (task_dir / "environment").mkdir(parents=True, exist_ok=True)
    (task_dir / "solution").mkdir(parents=True, exist_ok=True)
    (task_dir / "tests").mkdir(parents=True, exist_ok=True)
    (task_dir / "task.toml").write_text(
        'version = "1.0"\n\n'
        "[metadata]\n"
        'language = "en"\n'
        f'reward_type = "{reward_type}"\n'
        'summary = "Compute weighted totals."\n'
        'task_description = "Read /app/input.txt and write /app/out.txt."\n'
        'scoring_criteria = "Exact value gets full score."\n\n'
        "[agent]\n"
        "timeout_sec = 300\n\n"
        "[verifier]\n"
        "timeout_sec = 120\n\n"
        "[environment]\n"
        "cpus = 2\n"
        "memory_mb = 2048\n",
        encoding="utf-8",
    )
    (task_dir / "instruction.md").write_text(
        "Read `/app/input.txt` and write the computed total to `/app/out.txt`.\n",
        encoding="utf-8",
    )
    (task_dir / "environment/input.txt").write_text("10\n20\n", encoding="utf-8")
    solve = task_dir / "solution/solve.sh"
    solve.write_text("#!/usr/bin/env bash\nset -euo pipefail\necho 30 > /app/out.txt\n", encoding="utf-8")
    solve.chmod(0o755)
    test_sh = task_dir / "tests/test.sh"
    test_sh.write_text(
        "#!/usr/bin/env bash\nset -euo pipefail\nmkdir -p /logs/verifier\n"
        'if [ "$(cat /app/out.txt 2>/dev/null)" = "30" ]; then echo 1 > /logs/verifier/reward.txt; else echo 0 > /logs/verifier/reward.txt; fi\n',
        encoding="utf-8",
    )
    test_sh.chmod(0o755)
    return task_dir


def test_init_task_passes_static_check_cleanly(tmp_path: Path) -> None:
    r_init = se(["benchmark", "init", "my-bench/task-init"], home=tmp_path, env={})
    assert r_init.code == 0, r_init.err
    r_static = se(["benchmark", "check", "static", "my-bench/task-init", "--json"], home=tmp_path, env={})
    assert r_static.code == 0, r_static.out + r_static.err
    data = r_static.json()
    assert data["stage"] == "static"
    assert data["passed"] is True
    assert data["error_count"] == 0
    assert data["tasks"][0]["reward_type"] == "continuous"


def test_static_check_enforces_reward_type_gpu_dind_perms_image_network_and_leaks(tmp_path: Path) -> None:
    # 1) Missing metadata.reward_type -> error
    t1 = _make_clean_task(tmp_path / "missing-rt")
    (t1 / "task.toml").write_text('version = "1.0"\n\n[metadata]\nlanguage = "en"\n', encoding="utf-8")
    r1 = se(["benchmark", "check", "static", str(t1), "--json"], home=tmp_path, env={})
    assert r1.code == 1
    assert any("reward_type" in e for e in r1.json()["tasks"][0]["errors"])

    # 2) GPU configured -> error (unsupported)
    t2 = _make_clean_task(tmp_path / "with-gpu")
    (t2 / "task.toml").write_text((t2 / "task.toml").read_text() + "gpus = 1\n", encoding="utf-8")
    r2 = se(["benchmark", "check", "static", str(t2), "--json"], home=tmp_path, env={})
    assert r2.code == 1
    assert any("GPU" in e for e in r2.json()["tasks"][0]["errors"])

    # 3) Timeout too short / too long -> WARNING only (exit 0, not error!)
    t3 = _make_clean_task(tmp_path / "long-timeout")
    toml_t3 = (t3 / "task.toml").read_text().replace("timeout_sec = 300", "timeout_sec = 9000").replace("timeout_sec = 120", "timeout_sec = 4000")
    (t3 / "task.toml").write_text(toml_t3, encoding="utf-8")
    r3 = se(["benchmark", "check", "static", str(t3), "--json"], home=tmp_path, env={})
    assert r3.code == 0, r3.json()
    warns = r3.json()["tasks"][0]["warnings"]
    assert any("7200" in w for w in warns) and any("3600" in w for w in warns)

    # 4) Missing +x executable permission on tests/test.sh -> error
    t4 = _make_clean_task(tmp_path / "no-exec")
    (t4 / "tests/test.sh").chmod(0o644)
    r4 = se(["benchmark", "check", "static", str(t4), "--json"], home=tmp_path, env={})
    assert r4.code == 1
    assert any("+x" in e for e in r4.json()["tasks"][0]["errors"])

    # 5) Docker-in-Docker + private registry + # syntax= + :latest warning + layer order warning
    t5 = _make_clean_task(tmp_path / "dind-and-img")
    (t5 / "environment/Dockerfile").write_text(
        "# syntax=docker/dockerfile:1\n"
        "FROM localhost:5000/myimg:latest\n"
        "COPY input.txt /app/input.txt\n"
        "RUN apt-get update && apt-get install -y docker-ce-cli\n",
        encoding="utf-8",
    )
    r5 = se(["benchmark", "check", "static", str(t5), "--json"], home=tmp_path, env={})
    assert r5.code == 1
    errs5 = r5.json()["tasks"][0]["errors"]
    warns5 = r5.json()["tasks"][0]["warnings"]
    assert any("syntax" in e for e in errs5)
    assert any("local/private registry" in e for e in errs5)
    assert any("Docker-in-Docker" in e for e in errs5)
    assert any(":latest" in w for w in warns5)
    assert any("COPY/ADD" in w for w in warns5)

    # 6) Use network_mode instead of the deprecated Internet switch.
    t6 = _make_clean_task(tmp_path / "no-net")
    (t6 / "task.toml").write_text((t6 / "task.toml").read_text() + "allow_internet = false\n", encoding="utf-8")
    r6 = se(["benchmark", "check", "static", str(t6), "--json"], home=tmp_path, env={})
    assert r6.code == 1
    assert any("allow_internet" in e for e in r6.json()["tasks"][0]["errors"])

    # 7) Hidden tests/ filename leaked into instruction.md -> error
    t7 = _make_clean_task(tmp_path / "leak-test")
    (t7 / "tests/hidden_golden.json").write_text('{"ans": 30}\n', encoding="utf-8")
    (t7 / "instruction.md").write_text(
        "Match the values in hidden_golden.json and write /app/out.txt.\n", encoding="utf-8"
    )
    r7 = se(["benchmark", "check", "static", str(t7), "--json"], home=tmp_path, env={})
    assert r7.code == 1
    assert any("hidden_golden.json" in e for e in r7.json()["tasks"][0]["errors"])

    # 8) Nested reference fixture under tests/reference/ whose basename matches an output in instruction.md -> allowed
    t8 = _make_clean_task(tmp_path / "nested-ref-ok")
    (t8 / "tests/reference/output").mkdir(parents=True, exist_ok=True)
    (t8 / "tests/reference/output/out.txt").write_text("30\n", encoding="utf-8")
    r8 = se(["benchmark", "check", "static", str(t8), "--json"], home=tmp_path, env={})
    assert r8.code == 0, r8.json()

    # 9) Omitting solution/solve.sh for open-ended/subjective tasks -> warning only, still passes
    t9 = _make_clean_task(tmp_path / "no-solve-ok")
    (t9 / "solution/solve.sh").unlink()
    r9 = se(["benchmark", "check", "static", str(t9), "--json"], home=tmp_path, env={})
    assert r9.code == 0, r9.json()
    assert any("solution/solve.sh" in w for w in r9.json()["tasks"][0]["warnings"])


def test_static_accepts_harbor_network_modes(tmp_path: Path) -> None:
    task = _make_clean_task(tmp_path / "network")
    config = task / "task.toml"
    original = config.read_text()
    for policy in (
        'network_mode = "public"',
        'network_mode = "no-network"',
        'network_mode = "allowlist"\nallowed_hosts = ["*.example.org", "1.1.1.1"]',
        'network_mode = "allowlist"\nallowed_hosts = []',
        '[verifier.environment]\nnetwork_mode = "no-network"',
    ):
        config.write_text(original + policy + "\n")
        result = se(["benchmark", "check", "static", str(task), "--json"], home=tmp_path)
        assert result.code == 0, result.out + result.err
        assert result.json()["passed"] is True


@pytest.mark.parametrize(("policy", "field"), [
    ('network_mode = "offline"', "environment.network_mode"),
    ('network_mode = false', "environment.network_mode"),
    ('network = {}', "environment.network"),
    ('allow_internet = true\nnetwork_mode = "no-network"', "environment.allow_internet"),
    ('allowed_hosts = ["example.org"]', "environment.allowed_hosts"),
    ('network_mode = "public"\nallowed_hosts = ["example.org"]', "environment.allowed_hosts"),
    ('network_mode = "allowlist"\nallowed_hosts = "example.org"', "environment.allowed_hosts"),
    ('network_mode = "allowlist"\nallowed_hosts = [1]', "environment.allowed_hosts"),
    ('network_mode = "allowlist"\nallowed_hosts = ["https://example.org/a"]', "environment.allowed_hosts"),
    ('network_mode = "allowlist"\nallowed_hosts = ["example.org:443"]', "environment.allowed_hosts"),
    ('network_mode = "allowlist"\nallowed_hosts = ["api.*.org"]', "environment.allowed_hosts"),
    ('network_mode = "allowlist"\nallowed_hosts = ["*.1.1.1.1"]', "environment.allowed_hosts"),
    ('network_mode = "allowlist"\nallowed_hosts = ["1.2.3.999"]', "environment.allowed_hosts"),
    ('[verifier.environment]\nnetwork_mode = "invalid"', "verifier.environment.network_mode"),
    ('[[steps]]\n[steps.agent]\nallowed_hosts = ["example.org"]', "steps[0].agent.allowed_hosts"),
    ('[[steps]]\n[steps.verifier]\nnetwork_mode = "allowlist"\nallowed_hosts = [" "]', "steps[0].verifier.allowed_hosts"),
])
def test_bad_network_declaration_stops_before_upload(tmp_path: Path, policy: str, field: str) -> None:
    task = _make_clean_task(tmp_path / "invalid")
    with (task / "task.toml").open("a") as f:
        f.write(policy + "\n")
    api = FakeApi()
    result = se(["benchmark", "check", str(task), "--no-wait", "--json"], home=tmp_path, api=api)
    assert result.code == 1, result.out + result.err
    assert any(field in message for message in result.json()["static"]["tasks"][0]["errors"])
    assert not api.sent


def test_bad_toml_does_not_hide_another_tasks_network_error(tmp_path: Path) -> None:
    directory = benchmark_dir(tmp_path / "my-bench")
    (directory / "task-1/task.toml").write_text("[environment\n")
    (directory / "task-2/task.toml").write_text('[metadata]\nreward_type="binary"\n[agent]\nnetwork_mode="unknown"\n')
    result = se(["benchmark", "check", "static", str(directory), "--json"], home=tmp_path)
    assert result.code == 1
    first, second = result.json()["tasks"]
    assert any("parse error" in msg for msg in first["errors"])
    assert any("agent.network_mode" in msg for msg in second["errors"])


def test_sandbox_check_no_wait_and_agent_check_submit_and_poll(tmp_path: Path) -> None:
    directory = benchmark_dir(tmp_path / "my-bench")
    config = directory / "task-1/task.toml"
    with config.open("a") as f:
        f.write('\n[environment]\nnetwork_mode = "allowlist"\nallowed_hosts = ["api.example.org"]\n'
                '[verifier]\nenvironment_mode = "separate"\n[verifier.environment]\nnetwork_mode = "no-network"\n')
    original = config.read_bytes()
    started = {
        "check_id": "chk_async_1",
        "tasks": ["task-1", "task-2"],
        "without_solution": ["task-1", "task-2"],
        "nop": eval_run("evr_nop_1", state="queued"),
        "oracle": None,
    }
    api = FakeApi({
        "POST /v1/checks": httpx.Response(202, json=started),
        "GET /v1/checks/chk_async_1": httpx.Response(200, json={
            "check_id": "chk_async_1",
            "workspace_id": "ws_1",
            "state": "ended",
            "oracle_min_score": 0.2,
            "nop_run_id": "evr_nop_1",
            "oracle_run_id": None,
            "created_at": "2026-12-23T00:00:00Z",
            "passed": True,
            "tasks": [{"task_id": "task-1", "nop": 0.0, "oracle": None, "nop_scores": [0.0, 0.0], "nop_delta": 0.0, "tests_hidden": True, "solution": False, "verdict": "no_solution", "passed": True, "error": None}],
        }),
        "GET /v1/eval-runs/evr_nop_1": httpx.Response(200, json=eval_run("evr_nop_1", state="finished")),
    })
    r_sbx = se(["benchmark", "check", "sandbox", str(directory), "--no-wait", "--json"], home=tmp_path, api=api)
    assert r_sbx.code == 0, r_sbx.err
    assert r_sbx.json()["check_id"] == "chk_async_1"
    assert r_sbx.json()["state"] == "running"

    r_sbx_poll = se(["benchmark", "check", "sandbox", "--check-id", "chk_async_1", "--json"], home=tmp_path, api=api)
    assert r_sbx_poll.code == 0, r_sbx_poll.err
    assert r_sbx_poll.json()["passed"] is True
    assert r_sbx_poll.json()["tasks"][0]["nop_scores"] == [0.0, 0.0]
    assert r_sbx_poll.json()["tasks"][0]["tests_hidden"] is True

    # Agent check submit (--no-wait) + poll (--check-id)
    agent_api = FakeApi({
        "POST /autobench/v1/checks/agent": httpx.Response(202, json={"check_id": "achk_1", "state": "running", "passed": None, "tasks": []}),
        "GET /autobench/v1/checks/agent/achk_1": httpx.Response(
            200,
            json={
                "check_id": "achk_1",
                "state": "ended",
                "passed": True,
                "strong_mean": 0.90,
                "weak_mean": 0.35,
                "benchmark_coverage_score": 0.88,
                "tasks": [
                    {"task_id": "task-1", "reward_type": "binary", "strong_score": 1.0, "weak_score": 0.0, "flags": [], "state": "passed", "reason": ""},
                    {"task_id": "task-2", "reward_type": "binary", "strong_score": 0.8, "weak_score": 0.7, "flags": [], "state": "passed", "reason": ""},
                ],
                "issues": [],
            },
        ),
    })
    r_ag1 = se(
        ["benchmark", "check", "agent", str(directory), "--no-wait", "--max-target-score", "0.9", "--json"],
        home=tmp_path,
        api=agent_api,
    )
    assert r_ag1.code == 0, r_ag1.err
    assert r_ag1.json()["check_id"] == "achk_1"
    assert r_ag1.json()["state"] == "running"
    for client in (api, agent_api):
        upload = next(req for req in client.sent if req.method == "POST")
        with tarfile.open(fileobj=io.BytesIO(upload.content), mode="r:gz") as archive:
            assert archive.extractfile("task-1/task.toml").read() == original

    r_ag2 = se(["benchmark", "check", "agent", "--check-id", "achk_1", "--json"], home=tmp_path, api=agent_api)
    assert r_ag2.code == 0, r_ag2.err
    assert r_ag2.json()["passed"] is True
    assert r_ag2.json()["strong_mean"] == 0.90

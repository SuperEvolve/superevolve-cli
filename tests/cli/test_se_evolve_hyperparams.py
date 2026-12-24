"""Tests for explicit search-tree hyperparameters, --dry-run, and direct `se evolve download`."""

from __future__ import annotations

import hashlib

import httpx
from se_fake import FakeApi, benchmark, se

CATALOG = {
    "defaults": {"dsh_runtime": "dsh-0.2.2", "runtime": "default"},
    "models": [
        {"id": "ark/a", "provider": "ark", "model": "a", "wires": ["responses", "chat"], "is_default": True},
    ],
}
SCENARIO = {
    "workspace_id": "ws_test", "id": "sc_1", "agent": "dsh", "runtime": "dsh-0.2.2",
    "model": "ark/a", "allowed_models": ["ark/a"], "name": "tree-agent", "benchmark": "bench",
    "head_snapshot_id": "snap_2", "active_snapshot_id": "snap_1",
    "objectives": ["score", "total_credits"], "activation_rule": {"mode": "manual_review"},
    "created_at": "2026-12-24T00:00:00Z", "updated_at": "2026-12-24T00:00:00Z",
}
RUN = {
    "id": "run_tree_1", "mode": "standard", "scenario_id": "sc_1", "benchmark": "bnv_" + "1" * 32,
    "status": "pending",
    "budget": {"max_proposals": 12, "max_trials": 80, "max_nodes": 20, "max_depth": 5, "concurrency": 4},
    "spent": {"proposals": 0, "trials": 0},
    "progress": {
        "current_step": 0, "proposals_done": 0, "max_proposals": 12, "phase": "queued",
        "trials_done": 0, "max_trials": 80, "active_eval_run_ids": [], "active_nodes": [],
        "best_train_score": None, "best_train_objectives": {}, "champion_dev_score": None,
        "champion_dev_objectives": {}, "pareto_frontier_size": 1, "message": "",
        "updated_at": "2026-12-24T00:00:00Z",
    },
    "session_id": None,
}


def test_evolve_start_accepts_explicit_tree_hyperparameters_without_effort(tmp_path):
    api = FakeApi({
        "GET /v1/models": CATALOG,
        "GET /molt/v1/scenarios": {"scenarios": [SCENARIO]},
        "GET /molt/v1/scenarios/{scenario_id}": SCENARIO,
        "GET /v1/benchmarks": {"benchmarks": [benchmark(runtime="dsh-0.2.2")]},
        "POST /molt/v1/evolve-runs": httpx.Response(201, json={"run": RUN}),
    })
    ran = se(
        [
            "evolve", "start", "--scenario", "sc_1",
            "--max-proposals", "12", "--max-trials", "80",
            "--max-nodes", "20", "--max-depth", "5", "--concurrency", "4",
            "--json",
        ],
        home=tmp_path,
        api=api,
    )
    assert ran.code == 0, ran.err
    assert api.bodies("POST", "/molt/v1/evolve-runs") == [{
        "scenario_id": "sc_1",
        "budget": {
            "max_proposals": 12,
            "max_trials": 80,
            "max_nodes": 20,
            "max_depth": 5,
            "concurrency": 4,
        },
    }]


def test_evolve_start_dry_run_makes_no_network_calls(tmp_path):
    api = FakeApi({})
    ran = se(
        [
            "evolve", "start", "--benchmark", "bench", "--name", "demo",
            "--objectives", "score,tool_credits,total_credits",
            "--max-proposals", "8", "--max-trials", "40",
            "--max-nodes", "12", "--max-depth", "4", "--concurrency", "3",
            "--dry-run", "--json",
        ],
        home=tmp_path,
        api=api,
    )
    assert ran.code == 0, ran.err
    payload = ran.json()
    assert payload["dry_run"] is True
    assert payload["budget"] == {
        "max_proposals": 8, "max_trials": 40, "max_nodes": 12, "max_depth": 4, "concurrency": 3,
    }
    assert payload["objectives"] == ["score", "tool_credits", "total_credits"]


def test_evolve_direct_download_verifies_sha256_without_approval(tmp_path):
    blob = b"fake-tar-gz-bundle-bytes"
    sha = hashlib.sha256(blob).hexdigest()
    api = FakeApi({
        "GET /molt/v1/scenarios/sc_1/snapshots/snap_2/bundle": httpx.Response(
            200, content=blob, headers={"x-bundle-sha256": sha, "content-type": "application/gzip"}
        ),
    })
    out_file = tmp_path / "pkg" / "snap_2.tar.gz"
    ran = se(["evolve", "download", "sc_1", "--snapshot", "snap_2", "-o", str(out_file), "--json"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    assert out_file.read_bytes() == blob
    assert ran.json()["sha256"] == sha

import http.server
import json
import os
import shutil
import subprocess
import tarfile
import threading
import tomllib
from typing import Any, ClassVar

import httpx
import pytest
from se_fake import (
    API,
    KEY,
    FakeApi,
    benchmark,
    benchmark_dir,
    check_view,
    error,
    eval_run,
    manifest,
    se,
    trial,
    version,
)

from superevolve_sdk import models


def test_push_packs_uploads_in_parts_and_reports_the_version(tmp_path):
    directory = benchmark_dir(tmp_path / "my-bench")
    api = FakeApi({
        "POST /v1/datasets/uploads": {"upload_id": "up_1", "state": "uploading", "parts": 1, "part_size": 8 << 20, "received": []},
        "PUT /v1/datasets/uploads/up_1/parts/1": {"part": 1, "size": 1},
        "POST /v1/datasets/uploads/up_1/complete": {"upload_id": "up_1", "state": "processing"},
        "GET /v1/datasets/uploads/up_1": [{"upload_id": "up_1", "state": "processing"}, {"upload_id": "up_1", "state": "ready", "result": version()}],
    })
    ran = se(["benchmark", "push", str(directory), "--version", "0.1.0", "--auto-split", "train=0.6,dev=0.2,test=0.2", "--stratify", "category", "--json"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    begin = api.bodies("POST", "/v1/datasets/uploads")[0]
    assert (begin["name"], begin["version"], begin["auto_split"], len(begin["sha256"])) == ("my-bench", "0.1.0", {"ratios": {"train": 0.6, "dev": 0.2, "test": 0.2}, "stratify": ["category"]}, 64)
    part = next(request for request in api.sent if request.method == "PUT")
    with tarfile.open(fileobj=__import__("io").BytesIO(part.content)) as archive:
        assert sorted(archive.getnames())[:2] == ["task-1", "task-1/instruction.md"]
    assert ran.json()["upload"]["result"]["version"] == 1
    human = se(["benchmark", "push", str(directory), "--version", "0.1.0"], home=tmp_path, api=FakeApi({"POST /v1/datasets/uploads": {"state": "ready", "already_registered": True, "result": version()}}))
    assert "already registered" in human.out and "v1  6 tasks (train 3 tasks, dev 1 task, test 2 tasks)" in human.out and "held out: test" in human.out


def test_push_refused_by_the_service_exits_1_with_the_tasks_and_a_wrong_command_line_uploads_nothing(tmp_path):
    directory = benchmark_dir(tmp_path / "my-bench")
    failed = {"upload_id": "up_1", "state": "failed", "error": "2 tasks cannot run", "error_code": "invalid_benchmark",
              "invalid_tasks": [{"task_id": "task-1", "error": "no tests/test.sh"}]}
    ran = se(["benchmark", "push", str(directory), "--version", "0.1.0", "--json"], home=tmp_path, api=FakeApi({"POST /v1/datasets/uploads": failed}))
    assert (ran.code, ran.json()["upload"]["error_code"]) == (1, "invalid_benchmark")
    api = FakeApi()
    for argv in (["--stratify", "category"], ["--auto-split", "train0.6"], ["--name", "Bad_Name"]):
        ran = se(["benchmark", "push", str(directory), "--version", "0.1.0", *argv, "--json"], home=tmp_path, api=api)
        assert ran.code == 2, argv
    assert se(["benchmark", "push", str(tmp_path / "missing"), "--version", "0.1.0", "--json"], home=tmp_path, api=api).error()["code"] == "invalid_input"
    (directory / "task-1" / "link").symlink_to("/etc/hosts")
    linked = se(["benchmark", "push", str(directory), "--version", "0.1.0", "--json"], home=tmp_path, api=api)
    assert (linked.code, linked.error()["code"], "neither a file nor a directory" in linked.error()["message"]) == (2, "invalid_input", True)
    assert se(["benchmark", "check", str(directory / "task-1"), "--json"], home=tmp_path, api=api).error()["code"] == "invalid_input"
    assert api.sent == []


def test_push_without_splits_says_how_the_service_will_split_and_how_to_choose(tmp_path):
    directory = benchmark_dir(tmp_path / "my-bench")
    api = FakeApi({"POST /v1/datasets/uploads": {"state": "ready", "already_registered": True, "result": version()}})
    plain = se(["benchmark", "push", str(directory), "--version", "0.1.0"], home=tmp_path, api=api)
    assert plain.code == 0, plain.err
    assert plain.err.startswith("Notice: No splits.json and no --auto-split: the service splits the tasks 60/20/20 into train, dev and test, and holds test out")
    assert "A task keeps its split once it is pushed" in plain.err and "--auto-split train=1" in plain.err
    assert '{"splits": {"train": [...], "dev": [...]}, "holdout": [...]}' in plain.err
    as_json = se(["benchmark", "push", str(directory), "--version", "0.1.0", "--json"], home=tmp_path, api=api)
    assert [notice["code"] for notice in as_json.notices()] == ["default_split"] and as_json.json()["upload"]["state"] == "ready"
    # Choosing a split, either way, is not told how to choose one.
    assert "Notice:" not in se(["benchmark", "push", str(directory), "--version", "0.1.0", "--auto-split", "train=1"], home=tmp_path, api=api).err
    (directory / "splits.json").write_text(json.dumps({"splits": {"train": ["task-1"]}, "holdout": []}))
    assert "Notice:" not in se(["benchmark", "push", str(directory), "--version", "0.1.0"], home=tmp_path, api=api).err


def test_rm_names_what_it_deletes(tmp_path):
    api = FakeApi({
        "GET /v1/datasets/my-bench": {"name": "my-bench", "versions": [version(1), version(2, version_tag="0.2.0")]},
        "DELETE /v1/datasets/my-bench": {"name": "my-bench", "deleted_versions": [1, 2], "remaining": []},
    })
    bare = se(["benchmark", "rm", "my-bench", "--json"], home=tmp_path, api=api)
    assert (bare.code, bare.error()["code"], api.sent) == (2, "usage", [])
    assert "--all" in bare.error()["message"]
    assert se(["benchmark", "rm", "my-bench", "--version", "1", "--all", "--json"], home=tmp_path, api=api).code == 2
    assert se(["benchmark", "rm", "my-bench", "--yes", "--json"], home=tmp_path, api=api).code == 2
    assert api.sent == []
    whole = se(["benchmark", "rm", "my-bench", "--all"], home=tmp_path, api=api)
    assert whole.out == "✓ Deleted the whole benchmark my-bench (v1, 0.2.0)\n"
    assert "version" not in api.sent[-1].url.params


def test_benchmark_versions_of_uploads_and_rm(tmp_path):
    api = FakeApi({
        "GET /v1/datasets": {"datasets": [{"name": "my-bench", "versions": [version()]}], "used_bytes": 3200},
        "GET /v1/datasets/my-bench": {"name": "my-bench", "versions": [version()]},
        "DELETE /v1/datasets/my-bench": {"name": "my-bench", "deleted_versions": [1], "remaining": [2]},
    })
    assert se(["benchmark", "versions"], home=tmp_path, api=api).out.splitlines() == [
        "Benchmark  Version  Tasks  Splits                       Size  Created",
        "my-bench   v1           6  train 3 · dev 1 · test 2*  3.1 KB  2026-11-27 02:36:29",
        "* held out: scores only, no per-task artifacts", "Used 3.1 KB"]
    removed = se(["benchmark", "rm", "my-bench", "--version", "1"], home=tmp_path, api=api)
    assert removed.out == "✓ Deleted v1 of my-bench; remaining: v2\n"
    assert api.sent[-1].url.params["version"] == "1"


def test_bench_lists_splits_with_the_held_out_note_and_a_splits_tasks(tmp_path):
    api = FakeApi({
        "GET /v1/benchmarks": {"benchmarks": [{**benchmark("tutorbench", {"train": 589, "dev": 147, "test": 737}), "description": "TutorBench"}]},
        "GET /v1/benchmarks/tutorbench/tasks": {"benchmark": "tutorbench", "version": 1, "split": "dev", "count": 2, "tasks": ["t-1", "t-2"]},
    })
    listed = se(["benchmark", "list"], home=tmp_path, api=api).out.splitlines()
    assert listed == ["Benchmark   Version  train  dev  test  Description", "tutorbench  v1         589  147  737*  TutorBench",
                      "* held out: scores only, no per-task artifacts"]
    tasks = se(["benchmark", "tasks", "tutorbench", "--split", "dev"], home=tmp_path, api=api)
    assert tasks.out == "t-1\nt-2\n" and api.sent[-1].url.params["split"] == "dev"
    assert se(["benchmark", "show", "nope", "--json"], home=tmp_path, api=api).error()["code"] == "benchmark_not_found"
    assert se(["benchmark", "list", "--split", "dev", "--json"], home=tmp_path, api=api).code == 2


def test_bench_jsonl_keeps_splits_without_requesting_task_metadata(tmp_path):
    route = "GET /v1/benchmarks/finance/tasks"
    items = [{"task_id": "a", "split": "train"}, {"task_id": "b", "split": "dev"}]
    data = {"benchmark": "finance", "version": 1, "split": None, "splits": ["train", "dev"],
            "count": 2, "tasks": ["a", "b"]}
    api = FakeApi({route: {**data, "items": items}})
    args = ["benchmark", "tasks", "finance", "--jsonl"]
    result = se(args, home=tmp_path, api=api)
    assert result.code == 0
    assert [json.loads(line) for line in result.out.splitlines()] == [
        {"benchmark": "finance", "version": 1, **item} for item in items
    ]
    assert "include_metadata" not in api.sent[-1].url.params
    assert se(args, home=tmp_path, api=FakeApi({route: data})).code != 0
    assert se([*args, "--json"], home=tmp_path, api=api).code == 2


def test_bench_exposes_all_fields_metadata_task_detail_and_jsonl_without_dropping_fields(tmp_path):
    bench_row = {
        **benchmark("finance-bench", {"train": 2, "dev": 1}),
        "description": "Finance tasks",
        "verified": True,
        "custom_extra_field": {"domain": "finance"},
    }
    tasks_payload = {
        "benchmark": "finance-bench",
        "version": 1,
        "split": None,
        "splits": ["train", "dev"],
        "count": 2,
        "tasks": ["t-1", "t-2"],
        "items": [
            {"task_id": "t-1", "split": "train", "digest": "d1", "metadata": {"difficulty": "hard", "tags": ["sql"]}},
            {"task_id": "t-2", "split": "dev", "digest": "d2", "metadata": {"difficulty": "easy", "tags": ["csv"]}},
        ],
    }
    detail_payload = {
        "name": "finance-bench",
        "workspace_id": "ws_test",
        "version_id": "bnv_" + "1" * 32,
        "version": 1,
        "task_id": "t-1",
        "split": "train",
        "digest": "d1",
        "sha256": "a" * 64,
        "size": 512,
        "metadata": {"difficulty": "hard", "tags": ["sql"]},
        "instruction": "# Solve SQL query\nReturn totals.",
        "instruction_truncated": False,
        "files": [{"path": "instruction.md", "size": 32, "sha256": "b" * 64, "executable": False}],
        "versions": [{"version": 1, "digest": "d1"}],
    }
    api = FakeApi({
        "GET /v1/benchmarks": {"benchmarks": [bench_row]},
        "GET /v1/benchmarks/finance-bench/tasks": tasks_payload,
        "GET /v1/benchmarks/finance-bench/tasks/t-1": detail_payload,
    })

    # L1: full field passthrough in --json and --jsonl
    cat_json = se(["benchmark", "list", "--json"], home=tmp_path, api=api)
    assert cat_json.code == 0, cat_json.err
    assert cat_json.json()["benchmarks"][0]["custom_extra_field"] == {"domain": "finance"}
    cat_jsonl = se(["benchmark", "list", "--jsonl"], home=tmp_path, api=api)
    assert cat_jsonl.code == 0 and json.loads(cat_jsonl.out.strip())["name"] == "finance-bench"

    # L2: omit --split and request --metadata in --json and --jsonl
    meta_json = se(["benchmark", "tasks", "finance-bench", "--metadata", "--json"], home=tmp_path, api=api)
    assert meta_json.code == 0, meta_json.err
    assert "split" not in api.sent[-1].url.params
    assert api.sent[-1].url.params["include_metadata"] == "true"
    assert meta_json.json()["items"][0]["metadata"] == {"difficulty": "hard", "tags": ["sql"]}

    meta_jsonl = se(["benchmark", "tasks", "finance-bench", "--metadata", "--jsonl"], home=tmp_path, api=api)
    assert meta_jsonl.code == 0
    rows = [json.loads(line) for line in meta_jsonl.out.splitlines()]
    assert [r["task_id"] for r in rows] == ["t-1", "t-2"]
    assert rows[0]["benchmark"] == "finance-bench" and rows[0]["split"] == "train"

    # L3: single task detail without full dataset pull
    detail_json = se(["benchmark", "show", "finance-bench", "t-1", "--json"], home=tmp_path, api=api)
    assert detail_json.code == 0, detail_json.err
    assert detail_json.json()["instruction"] == "# Solve SQL query\nReturn totals."
    detail_text = se(["benchmark", "show", "finance-bench", "t-1"], home=tmp_path, api=api)
    assert detail_text.code == 0 and "# Solve SQL query" in detail_text.out

    # Usage validation
    assert se(["benchmark", "list", "--metadata", "--json"], home=tmp_path, api=api).code == 2
    assert se(["benchmark", "show", "finance-bench", "t-1", "--split", "train", "--json"], home=tmp_path, api=api).code == 2


def test_run_sends_the_request_the_flags_say_and_waits_until_settled(tmp_path):
    readings = [eval_run(), eval_run(finished=1, mean=0.0), eval_run(state="finished", settled=True, finished=2, mean=0.5)]
    for reading in readings:
        reading["manifest"]["judge_model_snapshot"] = "acme/grade"
    api = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued", run_type="agent", model="ark/m", manifest={**manifest(), "judge_model_snapshot": "acme/grade"})), "GET /v1/eval-runs/evr_1": readings})
    ran = se(["eval", "run", "bench@2", "-s", "train", "-t", "agent", "-m", "ark/m", "--ak", "deadline_sec=600", "--tasks", "a", "b*",
              "-l", "2", "-n", "5", "-k", "2", "--runtime", "dsh-1", "--judge-model", "acme/grade"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    assert api.bodies("POST", "/v1/eval-runs") == [{
        "type": "agent", "benchmark": {"name": "bench", "version": 2, "split": "train"}, "concurrency": 5, "attempts": 2, "tasks": ["a", "b*"], "limit": 2,
        "sandbox": {"runtime": "dsh-1"}, "judge_model": "acme/grade", "agent": {"name": "dsh", "model": "ark/m", "kwargs": {"deadline_sec": 600}}}]
    assert "idempotency-key" in api.sent[0].headers
    assert "Submitted run evr_1 (concurrency 5, 2 attempts per task)" in ran.err and "finished 1/2" in ran.err and "mean score 0.500 (2 tasks)" in ran.out
    assert "se eval trials evr_1" in ran.out
    assert "Selected judge model: acme/grade" in ran.out


def test_an_evaluation_names_the_questions_it_leaves_out(tmp_path):
    left = [{"question": "late", "reason": "no_criteria"}]
    api = FakeApi({"POST /v1/benchmarks/bench/versions": {"version": 2, "tasks": 2, "made": False, "left_out": left, "graded_as_before": ["sum"]},
                   "POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued")), "GET /v1/eval-runs/evr_1": eval_run(state="finished", settled=True, finished=2, mean=0.5)})
    for more in ([], ["--no-wait"]):
        ran = se(["eval", "run", "bench", "-s", "train", "-t", "oracle", *more, "--json"], home=tmp_path, api=api)
        assert ran.code == 0, ran.err
        assert (ran.json()["left_out"], ran.json()["graded_as_before"]) == (left, ["sum"])


def test_grade_overrides_are_refused_before_upload_or_dry_run(tmp_path):
    api = FakeApi()
    for opts in ([], ["--dry-run"]):
        for pair in ("JUDGE_MODEL=ark/model", "GRADE_CAPTURED=1"):
            ran = se(["eval", "run", "bench", "-s", "dev", "--agent", "./local", "--verifier-env", pair, *opts, "--json"], home=tmp_path, api=api)
            assert ran.code == 2 and ran.error()["code"] == "usage" and "--judge-model" in ran.error()["message"]
    assert not api.sent


def test_accepted_run_with_a_different_judge_identifies_the_run_instead_of_reporting_success(tmp_path):
    queued = eval_run(state="queued", manifest={**manifest(), "judge_model_snapshot": "ark/unexpected"})
    api = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=queued)})
    ran = se(["eval", "run", "bench", "-t", "nop", "--judge-model", "ark/chosen", "--no-wait", "--json"], home=tmp_path, api=api)
    assert ran.code == 4
    issue = ran.error()
    assert (issue["code"], issue["eval_run_id"], issue["judge_model_snapshot"]) == ("judge_model_mismatch", "evr_1", "ark/unexpected")


def test_judge_dry_run_checks_the_platform_catalog_and_does_not_select_an_agent(tmp_path):
    api = FakeApi({
        "GET /v1/models": {"defaults": {"runtime": "default", "dsh_runtime": "dsh-1"},
                           "models": [{"id": "ark/judge", "provider": "ark", "model": "judge", "wires": ["chat"], "is_default": True}]},
        "GET /v1/benchmarks/bench/tasks": {"benchmark": "bench", "version": 3, "split": "train", "count": 1, "tasks": ["t"]},
    })
    argv = ["eval", "run", "bench", "-t", "oracle", "-s", "train", "--dry-run", "--json", "--judge-model"]
    ran = se([*argv, "ark/judge"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    assert ran.json()["request"] == {"type": "oracle", "benchmark": {"name": "bench", "split": "train"},
                                    "concurrency": 3, "attempts": 1, "judge_model": "ark/judge"}
    for model in ["bridge/judge", "missing", ""]:
        assert se([*argv, model], home=tmp_path, api=api).error()["code"] == "model_unavailable"
    assert all(req.method == "GET" for req in api.sent)


def test_an_agent_option_alone_makes_an_agent_run_and_with_t_nop_or_oracle_is_a_usage_error(tmp_path):
    # In 0.2, `se run bench --harness support@v2` (now --agent) went out as a nop run: the agent was
    # sent and never ran.
    for flags in (["--agent", "support@v2"], ["--harness", "codex"], ["-m", "ark/m"], ["--ak", "deadline_sec=60"]):
        api = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued", run_type="agent"))})
        ran = se(["eval", "run", "bench", "-s", "train", *flags, "--no-wait", "--json"], home=tmp_path, api=api)
        assert ran.code == 0, (flags, ran.err)
        assert api.bodies("POST", "/v1/eval-runs")[0]["type"] == "agent", flags
    for kind in ("nop", "oracle"):
        api = FakeApi()
        ran = se(["eval", "run", "bench", "-s", "train", "-t", kind, "--agent", "support@v2", "--json"], home=tmp_path, api=api)
        assert (ran.code, ran.error()["code"], api.sent) == (2, "usage", [])
        assert ran.error()["message"] == f"--agent make an agent run, but -t is {kind}: leave out -t, or write -t agent"
    # Nothing said: refused, with or without --dry-run, never a nop run whose 0 reads as an agent's.
    for more in ([], ["--dry-run"]):
        api = FakeApi()
        ran = se(["eval", "run", "bench", "-s", "train", *more, "--json"], home=tmp_path, api=api)
        assert (ran.code, ran.error()["code"], api.sent) == (2, "usage", [])


def test_run_uses_the_driver_selected_by_the_cli_and_sdk(tmp_path):
    for name in ("claude", "codex", "dsh"):
        api = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued"))})
        result = se(["eval", "run", "bench", "-t", "agent", "--harness", name, "-m", "ark/mock-one", "--no-wait"], home=tmp_path, api=api)
        assert result.code == 0, result.err
        request = models.StartEvalRunRequest.from_dict(api.bodies("POST", "/v1/eval-runs")[0])
        assert (request.agent.name, request.agent.model) == (models.StartEvalRunRequestAgentName(name), "ark/mock-one")


def test_run_in_a_sandbox_turn_names_its_session_so_the_result_comes_back_there(tmp_path):
    session = "sess_" + "cd" * 16
    api = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued"))})
    ran = se(["eval", "run", "bench", "-t", "nop", "-s", "dev", "--no-wait"], home=tmp_path, api=api, env={"SE_API": "https://api.test", "SE_KEY": "sk-sandbox", "SE_SESSION_ID": session})
    assert ran.code == 0, ran.err
    assert api.sent[0].headers.get("x-session-id") == session
    outside = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued"))})
    assert se(["eval", "run", "bench", "-t", "nop", "-s", "dev", "--no-wait"], home=tmp_path, api=outside, env={"SE_API": "https://api.test", "SE_KEY": "sk", "SE_SESSION_ID": ""}).code == 0
    assert "x-session-id" not in outside.sent[0].headers


def test_run_without_waiting_and_a_run_that_ends_failed(tmp_path):
    api = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued"))})
    ran = se(["eval", "run", "bench", "-t", "nop", "-s", "train", "--no-wait", "-q"], home=tmp_path, api=api)
    assert (ran.code, ran.out, api.bodies("POST", "/v1/eval-runs")[0]["type"]) == (0, "evr_1\n", "nop")
    failed = eval_run(state="failed", settled=True, error="a task image could not be built", error_code="env_build_failed",
                      invalid_tasks=[{"task_id": "t-1", "error": "apt-get failed"}])
    api = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued")), "GET /v1/eval-runs/evr_1": failed})
    ran = se(["eval", "run", "bench", "-t", "nop", "-s", "train", "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.json()["eval_run"]["error_code"]) == (1, "env_build_failed")
    watched = se(["eval", "status", "evr_1", "--watch"], home=tmp_path, api=FakeApi({"GET /v1/eval-runs/evr_1": failed}))
    assert watched.code == 1 and "t-1: apt-get failed" in watched.out
    assert se(["eval", "status", "evr_1"], home=tmp_path, api=FakeApi({"GET /v1/eval-runs/evr_1": failed})).code == 0


def test_run_uploads_a_harness_directory_first(tmp_path):
    candidate = tmp_path / "candidate"
    (candidate / "skills").mkdir(parents=True)
    (candidate / "cordis.patch.yml").write_text("- id: x\n")
    uploaded = {"candidate_id": "45de682c91e7c25f", "sha256": "4" * 64, "file_count": 1, "top_level": ["cordis.patch.yml", "skills"], "mounted_at": "/opt/bundle", "detected_agent": "dsh"}
    api = FakeApi({"POST /v1/harnesses/candidates": uploaded, "POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued"))})
    assert se(["eval", "run", "bench", "-s", "train", "--agent", str(candidate), "--no-wait"], home=tmp_path, api=api).code == 0
    assert api.bodies("POST", "/v1/eval-runs")[0]["harness"] == "45de682c91e7c25f"
    assert se(["eval", "run", "bench", "-s", "train", "--agent", "0123456789abcdef", "--no-wait"], home=tmp_path, api=api).code == 0
    shown = se(["agent", "candidate", str(candidate), "--json"], home=tmp_path, api=api)
    assert shown.json()["candidate_id"] == uploaded["candidate_id"]


def test_dry_run_picks_tasks_as_the_service_does_and_starts_nothing(tmp_path):
    tasks = {"benchmark": "bench", "version": 3, "split": "train", "count": 4, "tasks": ["t-1", "t-2", "x-1", "t-3"]}
    api = FakeApi({"GET /v1/benchmarks/bench/tasks": tasks})
    ran = se(["eval", "run", "bench", "-t", "nop", "-s", "train", "--tasks", "t-*", "x-1", "-l", "3", "-k", "2", "--dry-run", "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.json()["tasks"], ran.json()["trials"]) == (0, ["t-1", "t-2", "x-1"], 6)
    api.routes["GET /v1/benchmarks"] = {"benchmarks": [benchmark(splits={"train": 4})]}
    whole = se(["eval", "run", "bench", "-t", "nop", "--dry-run", "--json"], home=tmp_path, api=api)
    assert (whole.code, whole.json()["trials"]) == (0, 4)  # The one split there is.
    outside = se(["eval", "run", "bench", "-t", "nop", "-s", "train", "--tasks", "nope", "--dry-run", "--json"], home=tmp_path, api=api)
    assert (outside.code, outside.error()["code"], outside.error()["invalid_tasks"][0]["task_id"]) == (4, "tasks_not_in_split", "nope")
    assert all(request.method == "GET" for request in api.sent)


def test_status_includes_retries_but_each_trial_has_its_own_model_charges(tmp_path):
    usage = {
        "charged_credits": {"sum": 0.00109, "count": 4}, "model_credits": {"sum": 0.00009, "count": 1},
        "agent_model_credits": {"sum": 0.00003, "count": 1}, "verifier_model_credits": {"sum": 0.00006, "count": 1},
    }
    trials = [
        {**trial("t", None, trial_id="first", error_type="DriverFailure"),
         "usage": {"charged_credits": 0.00001, "agent_model_credits": 0.00001, "verifier_model_credits": None}},
        {**trial("t", 1.0, trial_id="second"),
         "usage": {"charged_credits": 0.00008, "agent_model_credits": 0.00002, "verifier_model_credits": 0.00006}},
    ]
    api = FakeApi({
        "GET /v1/eval-runs/evr_1": eval_run(state="finished", settled=True, finished=2, run_type="agent", retries=1, usage=usage),
        "GET /v1/eval-runs/evr_1/trials": {"trials": trials},
    })
    status = se(["eval", "status", "evr_1"], home=tmp_path, api=api).out
    assert "charged 0.00109 credits for this run" in status
    assert "models charged 0.00009 credits (agent 0.00003 credits, grading 0.00006 credits), 1 retry included" in status
    shown = se(["eval", "trials", "evr_1"], home=tmp_path, api=api).out
    # A task tried twice is told apart by its trial id; each trial shows what its models charged.
    assert shown.splitlines() == ["Task  State                     Score  Model credits  Trial",
                                  "t     finished · DriverFailure      -       0.000010  first",
                                  "t     finished                  1.000       0.000080  second",
                                  "2 trials in all, 1 with errors"]
    assert se(["eval", "status", "evr_1", "--json"], home=tmp_path, api=api).json()["eval_run"]["usage"] == usage
    assert se(["eval", "trials", "evr_1", "--json"], home=tmp_path, api=api).json()["trials"] == trials


def test_trials_of_a_held_out_run_answer_its_total_plainly(tmp_path):
    held = eval_run(state="finished", settled=True, finished=2, split="test", holdout=True, mean=0.75)
    api = FakeApi({"GET /v1/eval-runs/evr_1/trials": error(403, "held_out", "a held-out split answers totals only"), "GET /v1/eval-runs/evr_1": held})
    ran = se(["eval", "trials", "evr_1"], home=tmp_path, api=api)
    assert (ran.code, ran.out) == (0, "run evr_1 used the held-out split test, which gives the total score only: mean score 0.750 (2 tasks)\n")
    assert se(["eval", "trials", "evr_1", "--json"], home=tmp_path, api=api).json()["held_out"] is True
    open_run = FakeApi({"GET /v1/eval-runs/evr_1/trials": {"trials": [trial("t-1", 1.0), trial("t-2", None, error_type="AgentTimeoutError")]}})
    lines = se(["eval", "trials", "evr_1"], home=tmp_path, api=open_run).out.splitlines()
    assert lines == ["Task  State                         Score  Model credits", "t-1   finished                      1.000              -",
                     "t-2   finished · AgentTimeoutError      -              -", "2 trials in all, 1 with errors"]
    zh = se(["eval", "trials", "evr_1"], home=tmp_path, api=open_run, env={"SE_API": API, "SE_KEY": KEY, "LC_ALL": "zh_CN.UTF-8"}).out.splitlines()
    assert zh[:2] == ["题目  状态                         得分  模型积分", "t-1   已完成                      1.000         -"]


def test_artifacts_by_task_name_and_download_of_every_file(tmp_path):
    api = FakeApi({
        "GET /v1/eval-runs/evr_1/trials": {"trials": [trial("t-1", 1.0), trial("t-2", 0.0, readable=False)]},
        "GET /v1/eval-runs/evr_1/trials/tr_t-1/artifacts": {"files": [{"path": "agent/trajectory.json", "size": 2}, {"path": "verifier/reward.txt", "size": 2}]},
        "GET /v1/eval-runs/evr_1/trials/tr_t-1/artifacts/{path}": lambda request: httpx.Response(200, content=request.url.raw_path.split(b"/")[-1]),
    })
    listed = se(["eval", "artifacts", "evr_1", "t-1"], home=tmp_path, api=api)
    assert listed.out.split() == ["Size", "Path", "2", "B", "agent/trajectory.json", "2", "B", "verifier/reward.txt"]
    content = se(["eval", "artifacts", "evr_1", "t-1", "agent/trajectory.json"], home=tmp_path, api=api)
    assert content.raw == b"agent%2Ftrajectory.json"
    out = tmp_path / "records"
    ran = se(["eval", "download", "evr_1", "-o", str(out), "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.json()["files"], ran.json()["skipped"][0]["trial_id"]) == (0, 2, "tr_t-2")
    assert (out / "t-1__abc" / "verifier" / "reward.txt").read_bytes() == b"verifier%2Freward.txt"
    twice = FakeApi({"GET /v1/eval-runs/evr_1/trials": {"trials": [trial("t-1", 1.0, trial_id="a"), trial("t-1", 0.0, trial_id="b")]}})
    assert se(["eval", "artifacts", "evr_1", "t-1", "--json"], home=tmp_path, api=twice).error()["code"] == "trial_ambiguous"


def test_check_runs_nop_and_oracle_and_fails_on_a_task_the_service_judged_failing(tmp_path):
    directory = benchmark_dir(tmp_path / "my-bench")
    started = {"check_id": "chk_1", "tasks": ["task-1", "task-2"], "without_solution": [], "nop": eval_run("evr_nop", state="queued"), "oracle": eval_run("evr_oracle", state="queued")}
    api = FakeApi({
        "POST /v1/checks": httpx.Response(202, json=started),
        "GET /v1/eval-runs/evr_nop": eval_run("evr_nop", state="finished", settled=True, finished=2, mean=0.5),
        "GET /v1/eval-runs/evr_oracle": eval_run("evr_oracle", state="finished", settled=True, finished=2, mean=1.0),
        "GET /v1/checks/chk_1": check_view([("task-1", "passed"), ("task-2", "nop_scored")]),
    })
    ran = se(["benchmark", "check", str(directory), "--json"], home=tmp_path, api=api)
    assert ran.code == 1, ran.err
    assert [(row["task"], row["verdict"], row["passed"]) for row in ran.json()["tasks"]] == [("task-1", "passed", True), ("task-2", "nop_scored", False)]
    assert ran.json()["check_id"] == "chk_1"
    sent = next(request for request in api.sent if request.url.path == "/v1/checks")
    assert sent.headers["content-type"] == "application/gzip"
    human = se(["benchmark", "check", str(directory)], home=tmp_path, api=api)
    assert "doing nothing scores, so the tests are too loose" in human.out and "1 task did not pass" in human.out

    # A task without a reference solution is judged by nop alone, and passes when doing nothing scores 0.
    single = FakeApi({**api.routes, "POST /v1/checks": httpx.Response(202, json={**started, "tasks": ["task-1"], "oracle": None, "without_solution": ["task-1"]}),
                      "GET /v1/checks/chk_1": check_view([("task-1", "no_solution")], oracle_run=None)})
    ran = se(["benchmark", "check", str(directory / "task-1"), "--json"], home=tmp_path, api=single)
    assert (ran.code, ran.json()["tasks"][0]["verdict"], ran.json()["oracle_run"]) == (0, "no_solution", None)
    with tarfile.open(fileobj=__import__("io").BytesIO(next(r for r in single.sent if r.url.path == "/v1/checks").content)) as archive:
        assert "task-1/task.toml" in archive.getnames()


def test_check_says_the_pass_line_the_service_judged_by(tmp_path):
    directory = benchmark_dir(tmp_path / "my-bench")
    started = {"check_id": "chk_1", "tasks": ["task-1", "task-2"], "without_solution": [], "nop": eval_run("evr_nop", state="queued"), "oracle": eval_run("evr_oracle", state="queued")}
    api = FakeApi({
        "POST /v1/checks": httpx.Response(202, json=started),
        "GET /v1/eval-runs/evr_nop": eval_run("evr_nop", state="finished", settled=True, finished=2, mean=0.0),
        "GET /v1/eval-runs/evr_oracle": eval_run("evr_oracle", state="finished", settled=True, finished=2, mean=0.35),
        "GET /v1/checks/chk_1": check_view([("task-1", "passed"), ("task-2", "oracle_too_low")], oracle_min_score=0.3),
    })
    ran = se(["benchmark", "check", str(directory)], home=tmp_path, api=api)
    assert ran.code == 1, ran.err
    assert "the reference solution must score above 0.3" in ran.out

    # A task its check did not run is not called broken: it is to be checked again.
    api.routes["GET /v1/checks/chk_1"] = check_view([("task-1", "passed"), ("task-2", "not_run")])
    ran = se(["benchmark", "check", str(directory)], home=tmp_path, api=api)
    assert ran.code == 1 and "1 task was not run" in ran.out and "did not pass" not in ran.out, ran.out


def test_check_stops_on_missing_files_before_uploading(tmp_path):
    directory = benchmark_dir(tmp_path / "my-bench")
    (directory / "task-2" / "tests" / "test.sh").unlink()
    api = FakeApi()
    ran = se(["benchmark", "check", str(directory), "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.json()["local_problems"], api.sent) == (1, [{"task": "task-2", "missing": "tests/test.sh"}], [])


def test_init_writes_a_task_that_has_every_file_check_needs(tmp_path):
    ran = se(["benchmark", "init", "my-bench/task-001"], home=tmp_path, env={})
    task = tmp_path / "my-bench" / "task-001"
    assert ran.code == 0 and "se benchmark check my-bench/task-001" in ran.out
    assert all((task / name).is_file() for name in ("task.toml", "instruction.md", "tests/test.sh", "tests/judge.py", "solution/solve.sh", "environment/input.txt"))
    assert (task / "tests" / "test.sh").stat().st_mode & 0o111
    assert se(["benchmark", "init", "my-bench/task-001", "--json"], home=tmp_path, env={}).error()["code"] == "invalid_input"


def test_init_writes_no_image_of_its_own_and_names_the_managed_judge_as_super_eval_accepts(tmp_path):
    assert se(["benchmark", "init", "task"], home=tmp_path, env={}).code == 0
    task = tmp_path / "task"
    # A Dockerfile (or docker_image) makes a task image, which needs custom images; this task runs on the runtime.
    assert sorted(p.name for p in (task / "environment").iterdir()) == ["input.txt"]
    config = tomllib.loads((task / "task.toml").read_text())
    assert "docker_image" not in config["environment"] and config["environment"]["workdir"] == "/app"
    # super-eval's managed judge: each judge variable names itself, exactly.
    assert config["verifier"]["env"] == {name: "${" + name + "}" for name in ("OPENAI_API_KEY", "OPENAI_BASE_URL", "JUDGE_MODEL")}


def test_init_environment_names_a_prepared_environment_and_refuses_a_malformed_ref(tmp_path):
    assert se(["benchmark", "init", "task", "--environment", "python-312@v1"], home=tmp_path, env={}).code == 0
    assert json.loads((tmp_path / "task" / "environment" / "se-environment.json").read_text()) == {"ref": "python-312@v1"}
    for ref in ("python-312", "Python@v1", "python@v0"):
        ran = se(["benchmark", "init", f"other-{ref}", "--environment", ref, "--json"], home=tmp_path, env={})
        assert (ran.code, ran.error()["code"]) == (2, "usage"), ref
        assert not (tmp_path / f"other-{ref}").exists()


class _Judge(http.server.BaseHTTPRequestHandler):
    """A model gateway that answers every chat completion with the class's `answer`."""

    answer = "YES"
    seen: ClassVar[list[dict[str, Any]]] = []

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        type(self).seen.append({"path": self.path, "authorization": self.headers["authorization"], "user_agent": self.headers["user-agent"], **body})
        reply = json.dumps({"choices": [{"message": {"role": "assistant", "content": type(self).answer}}]}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)

    def log_message(self, *args: Any) -> None:
        pass


@pytest.mark.parametrize(("output", "explanation", "answer", "reward"), [
    ("15\n", "I added them with awk.", "YES", "1"),
    ("15\n", "I added them with awk.", "**NO.**", "0.5"),
    ("15\n", None, "YES", "0.5"),
    ("14\n", "I added them.", "YES", "0"),
    (None, None, "YES", "0"),
])
def test_init_grader_checks_the_sum_and_asks_the_judge_model(tmp_path, output, explanation, answer, reward):
    """The task's own tests/test.sh and tests/judge.py, run with /app, /tests and /logs moved into a
    temporary directory, against a gateway that answers as SuperEval's would."""
    assert se(["benchmark", "init", "task"], home=tmp_path, env={}).code == 0
    root = tmp_path / "trial"
    for name in ("app", "tests", "logs/verifier"):
        (root / name).mkdir(parents=True)
    shutil.copytree(tmp_path / "task" / "tests", root / "tests", dirs_exist_ok=True)
    if output is not None:
        (root / "app" / "output.txt").write_text(output)
    if explanation is not None:
        (root / "app" / "explanation.txt").write_text(explanation)
    script = (root / "tests" / "test.sh").read_text().replace("/app/", f"{root}/app/").replace("/tests/", f"{root}/tests/").replace("/logs/", f"{root}/logs/")
    _Judge.answer, _Judge.seen = answer, []
    server = http.server.HTTPServer(("127.0.0.1", 0), _Judge)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        env = {"PATH": os.environ["PATH"], "OPENAI_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1", "OPENAI_API_KEY": "sev_trial", "JUDGE_MODEL": "ark/judge"}
        ran = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, check=False)
    finally:
        server.shutdown()
    assert ran.returncode == 0, ran.stderr
    assert (root / "logs" / "verifier" / "reward.txt").read_text().strip() == reward
    asked = output == "15\n" and explanation is not None
    assert len(_Judge.seen) == (1 if asked else 0)
    if asked:
        seen = _Judge.seen[0]
        assert (seen["path"], seen["model"], seen["authorization"]) == ("/v1/chat/completions", "ark/judge", "Bearer sev_trial")
        assert seen["user_agent"] == "se-task-judge/1" and explanation in seen["messages"][0]["content"]


def test_init_grader_scores_nothing_when_the_judge_cannot_be_asked(tmp_path):
    assert se(["benchmark", "init", "task"], home=tmp_path, env={}).code == 0
    root = tmp_path / "trial"
    for name in ("app", "logs/verifier"):
        (root / name).mkdir(parents=True)
    shutil.copytree(tmp_path / "task" / "tests", root / "tests")
    (root / "app" / "output.txt").write_text("15\n")
    (root / "app" / "explanation.txt").write_text("I added them.")
    script = (root / "tests" / "test.sh").read_text().replace("/app/", f"{root}/app/").replace("/tests/", f"{root}/tests/").replace("/logs/", f"{root}/logs/")
    env = {"PATH": os.environ["PATH"], "OPENAI_BASE_URL": "http://127.0.0.1:9/v1", "OPENAI_API_KEY": "sev_trial", "JUDGE_MODEL": "ark/judge"}
    ran = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, check=False)
    assert ran.returncode != 0 and not (root / "logs" / "verifier" / "reward.txt").exists()


def test_tasks_and_cancel(tmp_path):
    api = FakeApi({"GET /v1/eval-runs": {"eval_runs": [eval_run(created_at="2026-12-05T01:02:03Z")]},
                   "POST /v1/eval-runs/evr_1/cancel": {"eval_run_id": "evr_1", "cancel_requested": True, "state": "cancelling"}})
    listed = se(["eval", "list", "-l", "5"], home=tmp_path, api=api).out.splitlines()
    assert listed[0].split() == ["Run", "State", "Type", "Benchmark", "Finished", "Rewards", "Submitted"]
    assert listed[1].split() == ["evr_1", "running", "nop", "bench@1/train", "0/2", "-", "2026-12-05", "01:02:03"]
    assert api.sent[0].url.params["limit"] == "5"
    assert se(["eval", "cancel", "evr_1"], home=tmp_path, api=api).out == "Asked to cancel run evr_1 (now cancelling)\n"


def test_a_file_cut_off_midway_is_a_connection_error(tmp_path):
    from se_fake import CutBody

    api = FakeApi({"GET /v1/eval-runs/evr_1/trials": {"trials": [trial("t-1", 1.0)]},
                   "GET /v1/eval-runs/evr_1/trials/tr_t-1/artifacts/{path}": lambda request: httpx.Response(200, stream=CutBody(b"half"))})
    ran = se(["eval", "artifacts", "evr_1", "t-1", "agent/trajectory.json", "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.error()["code"]) == (5, "connection_failed")


def test_an_evaluated_agent_gets_the_workspace_s_tools_on_any_split(tmp_path):
    api = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued", run_type="agent"))})

    def run(target, split):
        return se(["eval", "run", "bench", "-s", split, "-t", target, "--ak", "tools=true", "--no-wait", "--json"], home=tmp_path, api=api)

    for split in ("train", "dev", "test"):
        assert run("agent", split).code == 0
    for target in ("oracle", "nop"):
        assert run(target, "train").code == 2
    assert [body["agent"]["kwargs"] for body in api.bodies("POST", "/v1/eval-runs")] == [{"tools": True}] * 3


def test_unanswered_check_reuses_the_same_key_and_repacked_bytes_until_the_verdict(tmp_path):
    import os
    directory = benchmark_dir(tmp_path / "bench") / "task-1"
    started = {"check_id": "chk_1", "tasks": ["task-1"], "without_solution": ["task-1"],
               "nop": eval_run("evr_nop", state="queued"), "oracle": None}

    def lost(request):
        raise httpx.ReadTimeout("lost response", request=request)

    api = FakeApi({
        "POST /v1/checks": [lost, httpx.Response(202, json=started)],
        "GET /v1/eval-runs/evr_nop": eval_run("evr_nop", state="finished", settled=True, finished=1, mean=0),
        "GET /v1/checks/chk_1": check_view([("task-1", "no_solution")], oracle_run=None),
    })
    def check():
        return se(["benchmark", "check", str(directory), "--json"], home=tmp_path, api=api)

    key = check().error()["idempotency_key"]
    os.utime(directory / "task.toml", (1000, 1000))
    assert check().json()["check_id"] == "chk_1"
    assert check().code == 0
    first, retry, fresh = [r for r in api.sent if r.url.path == "/v1/checks"]
    assert first.content == retry.content
    assert first.headers["idempotency-key"] == retry.headers["idempotency-key"] == key
    assert fresh.headers["idempotency-key"] != key


def test_init_can_select_task_language_independently_of_terminal(tmp_path):
    for language, instruction, answer in [("zh", "整数", "逐行累加"), ("en", "integers", "I added")]:
        result = se(["benchmark", "init", language, "--language", language], home=tmp_path)
        assert result.code == 0, result.err
        assert instruction in (tmp_path / language / "instruction.md").read_text()
        assert answer in (tmp_path / language / "solution/solve.sh").read_text()


def test_a_new_benchmark_without_a_version_says_that_nothing_is_held_out(tmp_path):
    directory = benchmark_dir(tmp_path / "my-bench")
    (directory / "benchmark.toml").write_text('title = "Ships the right goods"\n')
    questions = {"benchmark_id": "bmk_1", "revision": 1, "added": ["task-1"], "changed": [], "unchanged": [], "removed": [], "conflicts": [], "count": 1}
    api = FakeApi({"POST /v1/datasets/uploads": {"state": "ready", "already_registered": False, "questions": questions}})
    new = se(["benchmark", "push", str(directory), "--name", "fresh"], home=tmp_path, api=api)
    assert new.code == 0, new.err
    assert "every question is in train and none is held out" in new.err and "60/20/20" not in new.err
    assert "Notice:" not in se(["benchmark", "push", str(directory), "--name", "fresh", "--auto-split", "train=1"], home=tmp_path, api=api).err

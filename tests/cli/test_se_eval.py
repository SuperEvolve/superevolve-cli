import json
import tarfile

import httpx
from se_fake import (
    API,
    KEY,
    FakeApi,
    benchmark,
    benchmark_dir,
    check_view,
    error,
    eval_run,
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
    ran = se(["dataset", "push", str(directory), "--auto-split", "train=0.6,dev=0.2,test=0.2", "--stratify", "category", "--json"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    begin = api.bodies("POST", "/v1/datasets/uploads")[0]
    assert (begin["name"], begin["auto_split"], len(begin["sha256"])) == ("my-bench", {"ratios": {"train": 0.6, "dev": 0.2, "test": 0.2}, "stratify": ["category"]}, 64)
    part = next(request for request in api.sent if request.method == "PUT")
    with tarfile.open(fileobj=__import__("io").BytesIO(part.content)) as archive:
        assert sorted(archive.getnames())[:2] == ["task-1", "task-1/instruction.md"]
    assert ran.json()["upload"]["result"]["version"] == 1
    human = se(["dataset", "push", str(directory)], home=tmp_path, api=FakeApi({"POST /v1/datasets/uploads": {"state": "ready", "already_registered": True, "result": version()}}))
    assert "already registered" in human.out and "v1  6 tasks (train 3 tasks, dev 1 task, test 2 tasks)" in human.out and "held out: test" in human.out


def test_push_refused_by_the_service_exits_1_with_the_tasks_and_a_wrong_command_line_uploads_nothing(tmp_path):
    directory = benchmark_dir(tmp_path / "my-bench")
    failed = {"upload_id": "up_1", "state": "failed", "error": "2 tasks cannot run", "error_code": "invalid_benchmark",
              "invalid_tasks": [{"task_id": "task-1", "error": "no tests/test.sh"}]}
    ran = se(["dataset", "push", str(directory), "--json"], home=tmp_path, api=FakeApi({"POST /v1/datasets/uploads": failed}))
    assert (ran.code, ran.json()["upload"]["error_code"]) == (1, "invalid_benchmark")
    api = FakeApi()
    for argv in (["--stratify", "category"], ["--auto-split", "train0.6"], ["--name", "Bad_Name"]):
        ran = se(["dataset", "push", str(directory), *argv, "--json"], home=tmp_path, api=api)
        assert ran.code == 2, argv
    assert se(["dataset", "push", str(tmp_path / "missing"), "--json"], home=tmp_path, api=api).error()["code"] == "invalid_input"
    (directory / "task-1" / "link").symlink_to("/etc/hosts")
    linked = se(["dataset", "push", str(directory), "--json"], home=tmp_path, api=api)
    assert (linked.code, linked.error()["code"], "neither a file nor a directory" in linked.error()["message"]) == (2, "invalid_input", True)
    assert se(["check", str(directory / "task-1"), "--json"], home=tmp_path, api=api).error()["code"] == "invalid_input"
    assert api.sent == []


def test_dataset_list_show_and_rm(tmp_path):
    api = FakeApi({
        "GET /v1/datasets": {"datasets": [{"name": "my-bench", "versions": [version()]}], "used_bytes": 3200},
        "GET /v1/datasets/my-bench": {"name": "my-bench", "versions": [version()]},
        "DELETE /v1/datasets/my-bench": {"name": "my-bench", "deleted_versions": [1], "remaining": [2]},
    })
    assert se(["dataset", "list"], home=tmp_path, api=api).out.splitlines() == [
        "Benchmark  Version  Tasks  Splits                       Size  Created",
        "my-bench   v1           6  train 3 · dev 1 · test 2*  3.1 KB  2026-11-27 02:36:29",
        "* held out: scores only, no per-task artifacts", "Used 3.1 KB"]
    assert "sha256 " + "f" * 64 in se(["dataset", "show", "my-bench"], home=tmp_path, api=api).out
    removed = se(["dataset", "rm", "my-bench", "--version", "1", "--yes"], home=tmp_path, api=api)
    assert removed.out == "✓ Deleted v1 of my-bench; remaining: v2\n"
    assert api.sent[-1].url.params["version"] == "1"


def test_bench_lists_splits_with_the_held_out_note_and_a_splits_tasks(tmp_path):
    api = FakeApi({
        "GET /v1/benchmarks": {"benchmarks": [{**benchmark("tutorbench", {"train": 589, "dev": 147, "test": 737}), "description": "TutorBench"}]},
        "GET /v1/benchmarks/tutorbench/tasks": {"benchmark": "tutorbench", "version": 1, "split": "dev", "count": 2, "tasks": ["t-1", "t-2"]},
    })
    listed = se(["bench"], home=tmp_path, api=api).out.splitlines()
    assert listed == ["Benchmark   Version  train  dev  test  Description", "tutorbench  v1         589  147  737*  TutorBench",
                      "* held out: scores only, no per-task artifacts"]
    tasks = se(["bench", "tutorbench", "--split", "dev"], home=tmp_path, api=api)
    assert tasks.out == "t-1\nt-2\n" and api.sent[-1].url.params["split"] == "dev"
    assert se(["bench", "nope", "--json"], home=tmp_path, api=api).error()["code"] == "benchmark_not_found"
    assert se(["bench", "--split", "dev", "--json"], home=tmp_path, api=api).code == 2


def test_bench_jsonl_keeps_splits_without_requesting_task_metadata(tmp_path):
    route = "GET /v1/benchmarks/finance/tasks"
    items = [{"task_id": "a", "split": "train"}, {"task_id": "b", "split": "dev"}]
    data = {"benchmark": "finance", "version": 1, "split": None, "splits": ["train", "dev"],
            "count": 2, "tasks": ["a", "b"]}
    api = FakeApi({route: {**data, "items": items}})
    args = ["bench", "finance", "--tasks", "--jsonl"]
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
    cat_json = se(["bench", "--json"], home=tmp_path, api=api)
    assert cat_json.code == 0, cat_json.err
    assert cat_json.json()["benchmarks"][0]["custom_extra_field"] == {"domain": "finance"}
    cat_jsonl = se(["bench", "--jsonl"], home=tmp_path, api=api)
    assert cat_jsonl.code == 0 and json.loads(cat_jsonl.out.strip())["name"] == "finance-bench"

    # L2: omit --split and request --metadata in --json and --jsonl
    meta_json = se(["bench", "finance-bench", "--metadata", "--json"], home=tmp_path, api=api)
    assert meta_json.code == 0, meta_json.err
    assert "split" not in api.sent[-1].url.params
    assert api.sent[-1].url.params["include_metadata"] == "true"
    assert meta_json.json()["items"][0]["metadata"] == {"difficulty": "hard", "tags": ["sql"]}

    meta_jsonl = se(["bench", "finance-bench", "--metadata", "--jsonl"], home=tmp_path, api=api)
    assert meta_jsonl.code == 0
    rows = [json.loads(line) for line in meta_jsonl.out.splitlines()]
    assert [r["task_id"] for r in rows] == ["t-1", "t-2"]
    assert rows[0]["benchmark"] == "finance-bench" and rows[0]["split"] == "train"

    # L3: single task detail without full dataset pull
    detail_json = se(["bench", "finance-bench", "--task", "t-1", "--json"], home=tmp_path, api=api)
    assert detail_json.code == 0, detail_json.err
    assert detail_json.json()["instruction"] == "# Solve SQL query\nReturn totals."
    detail_text = se(["bench", "finance-bench", "--task", "t-1"], home=tmp_path, api=api)
    assert detail_text.code == 0 and "# Solve SQL query" in detail_text.out

    # Usage validation
    assert se(["bench", "--metadata", "--json"], home=tmp_path, api=api).code == 2
    assert se(["bench", "finance-bench", "--task", "t-1", "--split", "train", "--json"], home=tmp_path, api=api).code == 2


def test_run_sends_the_request_the_flags_say_and_waits_until_settled(tmp_path):
    readings = [eval_run(), eval_run(finished=1, mean=0.0), eval_run(state="finished", settled=True, finished=2, mean=0.5)]
    api = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued", run_type="agent", model="ark/m")), "GET /v1/eval-runs/evr_1": readings})
    ran = se(["run", "bench@2", "-s", "train", "-t", "agent", "-m", "ark/m", "--ak", "deadline_sec=600", "--tasks", "a", "b*",
              "-l", "2", "-n", "5", "-k", "2", "--runtime", "dsh-1", "--verifier-env", "JUDGE=x"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    assert api.bodies("POST", "/v1/eval-runs") == [{
        "type": "agent", "benchmark": {"name": "bench", "version": 2, "split": "train"}, "concurrency": 5, "attempts": 2, "tasks": ["a", "b*"], "limit": 2,
        "sandbox": {"runtime": "dsh-1"}, "verifier_env": {"JUDGE": "x"}, "agent": {"name": "dsh", "model": "ark/m", "kwargs": {"deadline_sec": 600}}}]
    assert "idempotency-key" in api.sent[0].headers
    assert "Submitted run evr_1 (concurrency 5, 2 attempts per task)" in ran.err and "finished 1/2" in ran.err and "mean score 0.500 (2 tasks)" in ran.out
    assert "se trials evr_1" in ran.out


def test_run_uses_the_driver_selected_by_the_cli_and_sdk(tmp_path):
    for name in ("claude", "codex", "dsh"):
        api = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued"))})
        result = se(["run", "bench", "-t", "agent", "--agent", name, "-m", "ark/mock-one", "--no-wait"], home=tmp_path, api=api)
        assert result.code == 0, result.err
        request = models.StartEvalRunRequest.from_dict(api.bodies("POST", "/v1/eval-runs")[0])
        assert (request.agent.name, request.agent.model) == (models.StartEvalRunRequestAgentName(name), "ark/mock-one")


def test_run_in_a_sandbox_turn_names_its_session_so_the_result_comes_back_there(tmp_path):
    session = "sess_" + "cd" * 16
    api = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued"))})
    ran = se(["run", "bench", "-s", "dev", "--no-wait"], home=tmp_path, api=api, env={"SE_API": "https://api.test", "SE_KEY": "sk-sandbox", "SE_SESSION_ID": session})
    assert ran.code == 0, ran.err
    assert api.sent[0].headers.get("x-session-id") == session
    outside = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued"))})
    assert se(["run", "bench", "-s", "dev", "--no-wait"], home=tmp_path, api=outside, env={"SE_API": "https://api.test", "SE_KEY": "sk", "SE_SESSION_ID": ""}).code == 0
    assert "x-session-id" not in outside.sent[0].headers


def test_run_without_waiting_and_a_run_that_ends_failed(tmp_path):
    api = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued"))})
    ran = se(["run", "bench", "-s", "train", "--no-wait", "-q"], home=tmp_path, api=api)
    assert (ran.code, ran.out, api.bodies("POST", "/v1/eval-runs")[0]["type"]) == (0, "evr_1\n", "nop")
    failed = eval_run(state="failed", settled=True, error="a task image could not be built", error_code="env_build_failed",
                      invalid_tasks=[{"task_id": "t-1", "error": "apt-get failed"}])
    api = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued")), "GET /v1/eval-runs/evr_1": failed})
    ran = se(["run", "bench", "-s", "train", "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.json()["eval_run"]["error_code"]) == (1, "env_build_failed")
    watched = se(["status", "evr_1", "--watch"], home=tmp_path, api=FakeApi({"GET /v1/eval-runs/evr_1": failed}))
    assert watched.code == 1 and "t-1: apt-get failed" in watched.out
    assert se(["status", "evr_1"], home=tmp_path, api=FakeApi({"GET /v1/eval-runs/evr_1": failed})).code == 0


def test_run_uploads_a_harness_directory_first(tmp_path):
    candidate = tmp_path / "candidate"
    (candidate / "skills").mkdir(parents=True)
    (candidate / "cordis.patch.yml").write_text("- id: x\n")
    uploaded = {"candidate_id": "45de682c91e7c25f", "sha256": "4" * 64, "file_count": 1, "top_level": ["cordis.patch.yml", "skills"], "mounted_at": "/opt/bundle", "detected_agent": "dsh"}
    api = FakeApi({"POST /v1/harnesses/candidates": uploaded, "POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued"))})
    assert se(["run", "bench", "-s", "train", "--harness", str(candidate), "--no-wait"], home=tmp_path, api=api).code == 0
    assert api.bodies("POST", "/v1/eval-runs")[0]["harness"] == "45de682c91e7c25f"
    assert se(["run", "bench", "-s", "train", "--harness", "0123456789abcdef", "--no-wait"], home=tmp_path, api=api).code == 0
    shown = se(["harness", "candidate", str(candidate), "--json"], home=tmp_path, api=api)
    assert shown.json()["candidate_id"] == uploaded["candidate_id"]


def test_dry_run_picks_tasks_as_the_service_does_and_starts_nothing(tmp_path):
    tasks = {"benchmark": "bench", "version": 3, "split": "train", "count": 4, "tasks": ["t-1", "t-2", "x-1", "t-3"]}
    api = FakeApi({"GET /v1/benchmarks/bench/tasks": tasks})
    ran = se(["run", "bench", "-s", "train", "--tasks", "t-*", "x-1", "-l", "3", "-k", "2", "--dry-run", "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.json()["tasks"], ran.json()["trials"]) == (0, ["t-1", "t-2", "x-1"], 6)
    outside = se(["run", "bench", "-s", "train", "--tasks", "nope", "--dry-run", "--json"], home=tmp_path, api=api)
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
    status = se(["status", "evr_1"], home=tmp_path, api=api).out
    assert "charged 0.00109 credits for this run" in status
    assert "models charged 0.00009 credits (agent 0.00003 credits, grading 0.00006 credits), 1 retry included" in status
    shown = se(["trials", "evr_1"], home=tmp_path, api=api).out
    # A task tried twice is told apart by its trial id; each trial shows what its models charged.
    assert shown.splitlines() == ["Task  State                     Score  Model credits  Trial",
                                  "t     finished · DriverFailure      -       0.000010  first",
                                  "t     finished                  1.000       0.000080  second",
                                  "2 trials in all, 1 with errors"]
    assert se(["status", "evr_1", "--json"], home=tmp_path, api=api).json()["eval_run"]["usage"] == usage
    assert se(["trials", "evr_1", "--json"], home=tmp_path, api=api).json()["trials"] == trials


def test_trials_of_a_held_out_run_answer_its_total_plainly(tmp_path):
    held = eval_run(state="finished", settled=True, finished=2, split="test", holdout=True, mean=0.75)
    api = FakeApi({"GET /v1/eval-runs/evr_1/trials": error(403, "held_out", "a held-out split answers totals only"), "GET /v1/eval-runs/evr_1": held})
    ran = se(["trials", "evr_1"], home=tmp_path, api=api)
    assert (ran.code, ran.out) == (0, "run evr_1 used the held-out split test, which gives the total score only: mean score 0.750 (2 tasks)\n")
    assert se(["trials", "evr_1", "--json"], home=tmp_path, api=api).json()["held_out"] is True
    open_run = FakeApi({"GET /v1/eval-runs/evr_1/trials": {"trials": [trial("t-1", 1.0), trial("t-2", None, error_type="AgentTimeoutError")]}})
    lines = se(["trials", "evr_1"], home=tmp_path, api=open_run).out.splitlines()
    assert lines == ["Task  State                         Score  Model credits", "t-1   finished                      1.000              -",
                     "t-2   finished · AgentTimeoutError      -              -", "2 trials in all, 1 with errors"]
    zh = se(["trials", "evr_1"], home=tmp_path, api=open_run, env={"SE_API": API, "SE_KEY": KEY, "LC_ALL": "zh_CN.UTF-8"}).out.splitlines()
    assert zh[:2] == ["题目  状态                         得分  模型积分", "t-1   已完成                      1.000         -"]


def test_artifacts_by_task_name_and_download_of_every_file(tmp_path):
    api = FakeApi({
        "GET /v1/eval-runs/evr_1/trials": {"trials": [trial("t-1", 1.0), trial("t-2", 0.0, readable=False)]},
        "GET /v1/eval-runs/evr_1/trials/tr_t-1/artifacts": {"files": [{"path": "agent/trajectory.json", "size": 2}, {"path": "verifier/reward.txt", "size": 2}]},
        "GET /v1/eval-runs/evr_1/trials/tr_t-1/artifacts/{path}": lambda request: httpx.Response(200, content=request.url.raw_path.split(b"/")[-1]),
    })
    listed = se(["artifacts", "evr_1", "t-1"], home=tmp_path, api=api)
    assert listed.out.split() == ["Size", "Path", "2", "B", "agent/trajectory.json", "2", "B", "verifier/reward.txt"]
    content = se(["artifacts", "evr_1", "t-1", "agent/trajectory.json"], home=tmp_path, api=api)
    assert content.raw == b"agent%2Ftrajectory.json"
    out = tmp_path / "records"
    ran = se(["download", "evr_1", "-o", str(out), "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.json()["files"], ran.json()["skipped"][0]["trial_id"]) == (0, 2, "tr_t-2")
    assert (out / "t-1__abc" / "verifier" / "reward.txt").read_bytes() == b"verifier%2Freward.txt"
    twice = FakeApi({"GET /v1/eval-runs/evr_1/trials": {"trials": [trial("t-1", 1.0, trial_id="a"), trial("t-1", 0.0, trial_id="b")]}})
    assert se(["artifacts", "evr_1", "t-1", "--json"], home=tmp_path, api=twice).error()["code"] == "trial_ambiguous"


def test_check_runs_nop_and_oracle_and_fails_on_a_task_the_service_judged_failing(tmp_path):
    directory = benchmark_dir(tmp_path / "my-bench")
    started = {"check_id": "chk_1", "tasks": ["task-1", "task-2"], "without_solution": [], "nop": eval_run("evr_nop", state="queued"), "oracle": eval_run("evr_oracle", state="queued")}
    api = FakeApi({
        "POST /v1/checks": httpx.Response(202, json=started),
        "GET /v1/eval-runs/evr_nop": eval_run("evr_nop", state="finished", settled=True, finished=2, mean=0.5),
        "GET /v1/eval-runs/evr_oracle": eval_run("evr_oracle", state="finished", settled=True, finished=2, mean=1.0),
        "GET /v1/checks/chk_1": check_view([("task-1", "passed"), ("task-2", "nop_scored")]),
    })
    ran = se(["check", str(directory), "--json"], home=tmp_path, api=api)
    assert ran.code == 1, ran.err
    assert [(row["task"], row["verdict"], row["passed"]) for row in ran.json()["tasks"]] == [("task-1", "passed", True), ("task-2", "nop_scored", False)]
    assert ran.json()["check_id"] == "chk_1"
    sent = next(request for request in api.sent if request.url.path == "/v1/checks")
    assert sent.headers["content-type"] == "application/gzip"
    human = se(["check", str(directory)], home=tmp_path, api=api)
    assert "doing nothing scores, so the tests are too loose" in human.out and "1 task did not pass" in human.out

    # A task without a reference solution is judged by nop alone, and passes when doing nothing scores 0.
    single = FakeApi({**api.routes, "POST /v1/checks": httpx.Response(202, json={**started, "tasks": ["task-1"], "oracle": None, "without_solution": ["task-1"]}),
                      "GET /v1/checks/chk_1": check_view([("task-1", "no_solution")], oracle_run=None)})
    ran = se(["check", str(directory / "task-1"), "--json"], home=tmp_path, api=single)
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
    ran = se(["check", str(directory)], home=tmp_path, api=api)
    assert ran.code == 1, ran.err
    assert "the reference solution scores under 0.3" in ran.out

    # A task its check did not run is not called broken: it is to be checked again.
    api.routes["GET /v1/checks/chk_1"] = check_view([("task-1", "passed"), ("task-2", "not_run")])
    ran = se(["check", str(directory)], home=tmp_path, api=api)
    assert ran.code == 1 and "1 task was not run" in ran.out and "did not pass" not in ran.out, ran.out


def test_check_stops_on_missing_files_before_uploading(tmp_path):
    directory = benchmark_dir(tmp_path / "my-bench")
    (directory / "task-2" / "tests" / "test.sh").unlink()
    api = FakeApi()
    ran = se(["check", str(directory), "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.json()["local_problems"], api.sent) == (1, [{"task": "task-2", "missing": "tests/test.sh"}], [])


def test_init_writes_a_task_that_has_every_file_check_needs(tmp_path):
    ran = se(["init", "my-bench/task-001"], home=tmp_path, env={})
    task = tmp_path / "my-bench" / "task-001"
    assert ran.code == 0 and "se check my-bench/task-001" in ran.out
    assert all((task / name).is_file() for name in ("task.toml", "instruction.md", "tests/test.sh", "solution/solve.sh", "environment/Dockerfile"))
    assert (task / "tests" / "test.sh").stat().st_mode & 0o111
    assert se(["init", "my-bench/task-001", "--json"], home=tmp_path, env={}).error()["code"] == "invalid_input"


def test_tasks_and_cancel(tmp_path):
    api = FakeApi({"GET /v1/eval-runs": {"eval_runs": [eval_run(created_at="2026-12-05T01:02:03Z")]},
                   "POST /v1/eval-runs/evr_1/cancel": {"eval_run_id": "evr_1", "cancel_requested": True, "state": "cancelling"}})
    listed = se(["tasks", "-l", "5"], home=tmp_path, api=api).out.splitlines()
    assert listed[0].split() == ["Run", "State", "Type", "Benchmark", "Finished", "Rewards", "Submitted"]
    assert listed[1].split() == ["evr_1", "running", "nop", "bench@1/train", "0/2", "-", "2026-12-05", "01:02:03"]
    assert api.sent[0].url.params["limit"] == "5"
    assert se(["cancel", "evr_1"], home=tmp_path, api=api).out == "Asked to cancel run evr_1 (now cancelling)\n"


def test_a_file_cut_off_midway_is_a_connection_error(tmp_path):
    from se_fake import CutBody

    api = FakeApi({"GET /v1/eval-runs/evr_1/trials": {"trials": [trial("t-1", 1.0)]},
                   "GET /v1/eval-runs/evr_1/trials/tr_t-1/artifacts/{path}": lambda request: httpx.Response(200, stream=CutBody(b"half"))})
    ran = se(["artifacts", "evr_1", "t-1", "agent/trajectory.json", "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.error()["code"]) == (5, "connection_failed")


def test_trial_tool_requires_explicit_agent_train_and_keeps_zero_price(tmp_path):
    api = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued", run_type="agent"))})
    grant = {"name": "sales.report", "max_charge_micro_credits": 0}
    option = "trial_tool=" + json.dumps(grant)

    def run(target, split, flag):
        return se(["run", "bench", "-s", split, "-t", target, "--ak", flag, "--no-wait", "--json"], home=tmp_path, api=api)

    assert run("agent", "train", option).code == 0
    for target, split in [("agent", "test"), ("agent", "dev"), ("oracle", "train"), ("nop", "train")]:
        assert run(target, split, option).code == 2
    assert run("agent", "train", "trial_tool=arbitrary").code == 2
    assert run("agent", "train", "web_search_max_micro_credits=10000").code == 2
    sent = api.bodies("POST", "/v1/eval-runs")
    assert len(sent) == 1
    assert sent[0]["agent"]["kwargs"] == {"trial_tool": grant}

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
        return se(["check", str(directory), "--json"], home=tmp_path, api=api)

    key = check().error()["idempotency_key"]
    os.utime(directory / "task.toml", (1000, 1000))
    assert check().json()["check_id"] == "chk_1"
    assert check().code == 0
    first, retry, fresh = [r for r in api.sent if r.url.path == "/v1/checks"]
    assert first.content == retry.content
    assert first.headers["idempotency-key"] == retry.headers["idempotency-key"] == key
    assert fresh.headers["idempotency-key"] != key

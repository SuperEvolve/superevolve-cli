"""Run the public command from argument parsing through the HTTP client and file system."""

import hashlib
import io
import json
import tarfile
from uuid import uuid4

import httpx
from se_fake import FakeApi, dropped, error, se

JOB = "job-" + "1" * 32
START = ["benchmark", "author", "start", "--driver", "codex", "--model", "model-a", "--title", "CSV", "--requirements", "加法"]
AGENT = "https://author.test"
ENV = {"SE_API": "https://platform.test", "SE_AUTOBENCH_API": AGENT, "SE_EVAL_API": "https://eval.test",
       "SE_KEY": "member-key", "SE_SESSION_ID": "sess_" + "1" * 32}


def upload(request):
    identifier = f"mat_{uuid4().hex}"
    assert int(request.headers["content-length"]) == len(request.content)
    return httpx.Response(201, json={
        "url": f"{AGENT}/v1/materials/{identifier}", "filename": request.url.params["filename"],
        "material_id": identifier, "size_bytes": len(request.content), "sha256": hashlib.sha256(request.content).hexdigest(),
    })


def job_view(status: str = "ready"):
    view = {
        "id": JOB, "workspace_id": "ws_test", "title": "CSV", "status": status, "revision": 1,
        "session_id": None, "updated_at": "2026-12-16T00:00:00Z", "error_code": None, "edit_failure": None,
        "ready_count": 8, "target_count": 8, "passed_count": 8, "failed_count": 0,
        "coverage_report": None, "quality": [], "lead_feedback": None,
    }
    if status == "input_required":
        view["lead_feedback"] = {"summary": "CSV", "questions": ["a+b?"], "blocked_reasons": []}
    return view


def test_environment_ref_is_refused_before_upload_or_job_creation(tmp_path):
    api = FakeApi({})
    (tmp_path / "input.csv").write_text("a,b\n18,24\n")
    result = se([*START, "--runtime", "python-312@v1", "--file", str(tmp_path / "input.csv"), "--json"],
                home=tmp_path, api=api, env=ENV)
    assert result.error()["code"] == "usage"
    assert "se-environment.json" in result.error()["message"]
    assert not api.sent


def test_delegate_with_material_then_answer_and_comment_on_the_same_task(tmp_path):
    api = FakeApi({
        "POST /v1/materials": upload,
        "POST /v1/jobs": job_view("ready"),
        f"GET /v1/jobs/{JOB}": job_view("input_required"),
        f"POST /v1/jobs/{JOB}/comments": job_view("ready"),
        f"POST /v1/jobs/{JOB}/cancel": job_view("cancelled"),
    })
    (tmp_path / "orders.csv").write_bytes(b"a,b\n\xff,2")
    def run(*args):
        ran = se([*args, "--json"], api=api, home=tmp_path, env=ENV)
        assert ran.code == 0, ran.err
        return ran.json()
    created = run(*START, "--name", "csv-add", "--file", "orders.csv", "--message-id", "create-1",
                  "--target-driver", "claude", "--target-model", "ark/a", "--target-agent", "support@v2", "--quality-rounds", "3")
    assert created["job"]["job_id"] == JOB
    assert api.sent[0].content == b"a,b\n\xff,2"
    assert api.sent[0].url.params["filename"] == "orders.csv"
    status = run("benchmark", "author", "status", JOB)
    assert status["job"]["lead_feedback"]["questions"] == ["a+b?"]
    run("benchmark", "author", "answer", JOB, "yes", "--message-id", "reply-1")
    run("benchmark", "author", "feedback", JOB, "fix", "--task", "csv-5", "--immediate")
    assert run("benchmark", "author", "cancel", JOB)["job"]["state"] == "cancelled"
    assert [(r.method, r.url.path) for r in api.sent[1:]] == [
        ("POST", "/v1/jobs"),
        ("GET", f"/v1/jobs/{JOB}"),
        ("POST", f"/v1/jobs/{JOB}/comments"),
        ("POST", f"/v1/jobs/{JOB}/comments"),
        ("POST", f"/v1/jobs/{JOB}/cancel"),
    ]
    assert all(r.url.host == "author.test" and r.headers["x-session-id"] == ENV["SE_SESSION_ID"] for r in api.sent)
    create_req = api.sent[1]
    assert create_req.headers["idempotency-key"] == "create-1"
    [new_body] = api.bodies("POST", "/v1/jobs")
    assert new_body["dataset_name"] == "csv-add" and new_body["quality_rounds"] == 3
    assert new_body["target"] == {"agent": "claude", "model": "ark/a", "harness": "support@v2"}
    assert new_body["materials"][0]["filename"] == "orders.csv"
    answer_req = api.sent[3]
    assert answer_req.headers["idempotency-key"] == "reply-1"
    answer_body, edit_body = api.bodies("POST", f"/v1/jobs/{JOB}/comments")
    assert answer_body == {"content": "yes"}
    assert edit_body == {"content": "fix", "task_id": "csv-5", "immediate": True}


def test_material_refusal_never_creates_a_job_and_a_lost_receipt_keeps_the_message_id(tmp_path):
    api = FakeApi({"POST /autobench/v1/materials": error(413, "material_too_large"), "POST /autobench/v1/jobs": dropped})
    (tmp_path / "big").write_bytes(b"data")
    failed = se([*START, "--file", "big", "--json"], home=tmp_path, api=api)
    assert failed.error()["code"] == "material_too_large" and len(api.sent) == 1
    lost = se([*START, "--message-id", "same", "--json"], home=tmp_path, api=api)
    assert lost.error()["message_id"] == "same"
    job_reqs = [r for r in api.sent if r.url.path == "/autobench/v1/jobs"]
    assert len(job_reqs) >= 1 and all(r.headers["idempotency-key"] == "same" for r in job_reqs)


def test_retry_after_lost_response_reuses_business_id_across_distinct_materials(tmp_path):
    # Exhaust in-process retries on runs 1 and 2 so cross-process delivery() reuse is verified.
    api = FakeApi({
        "POST /v1/materials": upload,
        "POST /v1/jobs": [
            dropped, dropped, dropped,
            error(502, "engine_unavailable"), error(502, "engine_unavailable"), error(502, "engine_unavailable"),
            job_view(),
            job_view(),
        ],
    })
    (tmp_path / "a.csv").write_bytes(b"a,b\n1,2")
    def run():
        return se([*START, "--file", "a.csv", "--json"], env=ENV, home=tmp_path, api=api)
    first, second = run(), run()
    assert first.error()["code"] == "connection_failed"
    assert second.error()["code"] == "engine_unavailable"
    received = run().json()
    assert first.error()["message_id"] == second.error()["message_id"] == received["message_id"]
    fourth = run().json()
    assert fourth["message_id"] != received["message_id"]
    sent_reqs = [r for r in api.sent if r.url.path == "/v1/jobs"]
    sent_bodies = api.bodies("POST", "/v1/jobs")
    assert len({b["materials"][0]["material_id"] for b in sent_bodies}) == 4
    assert all(r.headers["idempotency-key"] == received["message_id"] for r in sent_reqs[:-1])
    assert sent_reqs[-1].headers["idempotency-key"] == fourth["message_id"]


def test_idempotency_conflict_is_reported_as_refusal(tmp_path):
    api = FakeApi({"POST /autobench/v1/jobs": error(409, "idempotency_conflict")})
    ran = se([*START, "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.error()["code"]) == (4, "idempotency_conflict")


def test_publish_uses_the_authoritative_draft_and_follows_its_upload(tmp_path):
    version = {"workspace_id": "ws_test", "name": "csv-add", "version": 2, "sha256": "a" * 64, "size": 10, "tasks": 8,
               "splits": {"train": 8}, "holdout": [], "description": None, "runtime": None,
               "created_at": "2026-12-06T10:00:00Z", "stored": True, "split_source": "auto"}
    api = FakeApi({"GET /v1/drafts/{job_id}": {"name": "csv-add"},
                   "POST /v1/drafts/{job_id}/publish": {"state": "processing", "upload_id": "up_1"},
                   "GET /v1/datasets/uploads/{id}": {"state": "ready", "upload_id": "up_1", "result": version}})
    ran = se(["benchmark", "author", "publish", JOB, "--json"], home=tmp_path, api=api, env=ENV)
    assert ran.code == 0, ran.err
    assert ran.json()["upload"]["result"]["version"] == 2
    assert all(r.url.host == "eval.test" for r in api.sent)
    api.routes["POST /v1/drafts/{job_id}/publish"] = error(409, "dataset_conflict")
    assert se(["benchmark", "author", "publish", JOB, "--json"], home=tmp_path, api=api, env=ENV).error()["code"] == "dataset_conflict"


def archive(content=b"\xff\x00", filename="data.bin"):
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode="w:gz") as tar:
        for name, data in (("task.toml", b"version = '1.0'"), (filename, content)):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return output.getvalue()


def draft_api(blob, *, actual=None):
    sha = hashlib.sha256(blob).hexdigest()
    tasks = [{"task_id": f"csv-{n}", "sha256": sha, "size": len(blob)} for n in range(1, 9)]
    return FakeApi({
        "GET /v1/jobs/{id}/drafts": {"job_id": JOB, "name": "csv-add", "base_version": 1, "tasks": tasks},
        "GET /v1/jobs/{id}/drafts/{task}": lambda _: httpx.Response(200, content=blob if actual is None else actual, headers={"etag": f'"{sha}"'}),
        "PUT /v1/jobs/{id}/drafts/{task}": [{"task_id": "csv-5", "sha256": "d" * 64, "size": 100}, error(412, "draft_conflict")],
    })


def test_single_draft_round_trip_preserves_bytes_and_only_advances_the_receipted_revision(tmp_path):
    blob = archive()
    api = draft_api(blob)
    def run(*args):
        return se(["benchmark", "author", *args, "--json"], home=tmp_path, api=api, env=ENV)
    pulled = run("pull", JOB, "--task", "csv-5")
    assert pulled.code == 0, pulled.err
    assert pulled.json()["tasks"] == ["csv-5"] and len(api.sent) == 2
    task = tmp_path / JOB / "csv-5"
    assert (task / "data.bin").read_bytes() == b"\xff\x00"
    (task / "data.bin").write_bytes(b"\x01\xff")
    assert run("pull", JOB, "--task", "csv-5").error()["code"] == "tasks_exist"
    assert run("push", str(task)).code == 0
    request = api.sent[-1]
    assert request.headers["if-match"] == f'"{hashlib.sha256(blob).hexdigest()}"'
    assert request.url.path == f"/v1/jobs/{JOB}/drafts/csv-5"
    with tarfile.open(fileobj=io.BytesIO(request.content), mode="r:gz") as sent:
        assert sorted(sent.getnames()) == ["data.bin", "task.toml"]
        assert sent.extractfile("data.bin").read() == b"\x01\xff"
    refused = run("push", str(task))
    assert refused.error()["code"] == "draft_conflict"
    assert api.sent[-1].headers["if-match"] == '"' + "d" * 64 + '"'
    assert json.loads((task.parent / ".csv-5.se-draft.json").read_text())["sha256"] == "d" * 64


def test_download_rejects_corrupt_or_unsafe_bytes_before_any_task_is_placed(tmp_path):
    for api, code in ((draft_api(archive(), actual=b"bad"), "digest_mismatch"),
                      (draft_api(archive(filename="../../../../../escape")), "dataset_archive_invalid")):
        ran = se(["benchmark", "author", "pull", JOB, "--json"], home=tmp_path, api=api, env=ENV)
        assert ran.error()["code"] == code
        assert not (tmp_path / JOB).exists()


def test_a_failed_move_rolls_back_all_tasks_and_receipts(tmp_path, monkeypatch):
    from pathlib import Path
    into = tmp_path / "mine"
    into.mkdir()
    rename = Path.rename
    def fail(self, target):
        if target == into / "csv-2":
            raise OSError(28, "No space left on device")
        return rename(self, target)
    monkeypatch.setattr(Path, "rename", fail)
    ran = se(["benchmark", "author", "pull", JOB, "-o", "mine", "--json"], home=tmp_path, api=draft_api(archive()), env=ENV)
    assert ran.error()["code"] == "tasks_unplaced"
    assert list(into.iterdir()) == []


def test_restore_submits_only_the_verified_historical_task_with_current_draft_etag(tmp_path):
    blob = archive()
    old = hashlib.sha256(blob).hexdigest()
    current = "b" * 64
    source_id = "bnv_" + "1" * 32
    now = "2026-12-12T00:00:00Z"
    source = {"name": "csv-add", "workspace_id": "ws_" + "1" * 32, "task_id": "csv-5", "version": 1, "version_id": source_id,
              "digest": "d" * 64, "sha256": old, "size": len(blob), "split": "train"}
    target = {**source, "version": 2, "version_id": "bnv_" + "2" * 32, "digest": "e" * 64, "sha256": current, "size": 12}
    manifest = {"workspace_id": "ws_" + "1" * 32, "name": "csv-add", "base_version": 2, "job_id": JOB, "description": "",
                "metric_script_sha256": None, "runtime": None, "auto_split": None, "created_by": "user:x", "created_at": now,
                "updated_at": now, "published": None, "tasks": [{"task_id": "csv-5", "sha256": current, "size": 12, "updated_at": now}]}
    api = FakeApi({
        "GET /v1/drafts/{job_id}": manifest,
        "GET /v1/benchmarks/csv-add/tasks/csv-5/diff": {"from": source, "to": target, "files": []},
        f"GET /v1/benchmarks/{source_id}/tasks/csv-5/download": [httpx.Response(200, content=blob), httpx.Response(200, content=b"bad")],
        "PUT /v1/jobs/{job_id}/drafts/csv-5": {"task_id": "csv-5", "sha256": old, "size": len(blob)},
    })

    def restore():
        return se(["benchmark", "author", "restore", JOB, "--task", "csv-5", "--from-version", "1", "--json"], home=tmp_path, api=api, env=ENV)

    done = restore()
    assert done.code == 0, done.err
    assert (done.json()["from_version"], done.json()["sha256"]) == (1, old)
    assert dict(api.sent[1].url.params) == {"version": "2", "from": "1"}
    assert (api.sent[-1].headers["if-match"], api.sent[-1].content) == (f'"{current}"', blob)
    refused = restore()
    assert refused.code != 0 and api.sent[-1].method == "GET"
    manifest["tasks"][0]["sha256"] = "c" * 64
    assert restore().error()["code"] == "draft_conflict"
    assert len([r for r in api.sent if r.method == "PUT"]) == 1


def test_start_with_wait_returns_when_the_job_needs_an_answer_and_status_watch_fails_on_a_failed_job(tmp_path):
    api = FakeApi({
        "POST /v1/jobs": job_view("planning"),
        f"GET /v1/jobs/{JOB}": [job_view("authoring"), job_view("checking"), job_view("input_required")],
    })
    started = se([*START, "--wait", "--json"], home=tmp_path, api=api, env=ENV)
    assert started.code == 0, started.err
    assert started.json()["job"]["state"] == "input_required"
    assert [(r.method, r.url.path) for r in api.sent] == [("POST", "/v1/jobs")] + [("GET", f"/v1/jobs/{JOB}")] * 3
    # Without --wait it returns once the job is started, as before.
    once = FakeApi({"POST /v1/jobs": job_view("planning")})
    assert se([*START, "--json"], home=tmp_path, api=once, env=ENV).json()["job"]["state"] == "planning" and len(once.sent) == 1
    failed = FakeApi({f"GET /v1/jobs/{JOB}": [job_view("authoring"), job_view("failed")]})
    watched = se(["benchmark", "author", "status", JOB, "--watch", "--json"], home=tmp_path, api=failed, env=ENV)
    assert (watched.code, watched.json()["job"]["state"]) == (1, "failed")
    # A job that is already settled is not read again.
    ready = FakeApi({f"GET /v1/jobs/{JOB}": job_view("ready")})
    assert se(["benchmark", "author", "status", JOB, "--watch"], home=tmp_path, api=ready, env=ENV).code == 0 and len(ready.sent) == 1


def test_a_watch_that_loses_the_service_says_how_to_watch_again(tmp_path):
    api = FakeApi({f"GET /v1/jobs/{JOB}": [job_view("authoring"), dropped]})
    lost = se(["benchmark", "author", "status", JOB, "--watch", "--json"], home=tmp_path, api=api, env=ENV)
    assert (lost.code, lost.error()["code"], lost.error()["resume"]) == (5, "connection_failed", [f"se benchmark author status {JOB} --watch"])


def test_author_business_split_and_language(tmp_path):
    for title, request, flags, expected, phrase in [
        ("CLI", "全量回归测试", [], {"train": 1}, "使用中文"),
        ("Prose", "Comparison of two agents", [], {"train": 1}, "in English"),
        ("创作", "用英文出题，做智能体进化", [], {"train": .6, "dev": .2, "test": .2}, "in English"),
        ("回归", "跑一次回归", ["--auto-split", "train=0.8,test=0.2", "--language", "en"], {"train": .8, "test": .2}, "in English"),
        ("CSV", "Check CSV sums", ["--purpose", "comparison", "--language", "zh"], {"train": 1}, "使用中文"),
        ("CLI", "Check CLI behavior", [], None, "in English"),
    ]:
        api = FakeApi({"POST /v1/jobs": job_view()})
        ran = se(["benchmark", "author", "start", "--title", title, "--requirements", request, "--driver", "codex", *flags, "--json"],
                 api=api, home=tmp_path, env=ENV)
        assert ran.code == 0, ran.err
        [body] = api.bodies("POST", "/v1/jobs")
        assert body.get("auto_split", {}).get("ratios") == expected
        assert phrase in body["requirements"] and request in body["requirements"]


def test_split_preview_cannot_start_a_job(tmp_path):
    api = FakeApi({})
    for prompt, language, ratios in [
        ("回归测试订单导出", "zh", {"train": 1}),
        ("客服回归，不需要验收集", "zh", {"train": 1}),
        ("Search regression without a holdout", "en", {"train": 1}),
        ("Evaluate evolution with a holdout", "en", {"train": .6, "dev": .2, "test": .2}),
        ("Write in Chinese for a full regression", "zh", {"train": 1}),
    ]:
        result = se([*START[:-1], prompt, "--dry-run", "--json"], home=tmp_path, api=api, env=ENV)
        assert result.json() == {"language": language, "ratios": ratios}
    assert not api.sent


def test_preview_file_flags_do_not_start_a_job_or_overwrite_input(tmp_path):
    api = FakeApi({})
    src = tmp_path / "request.txt"
    src.write_text("Run a comparison of two invoice agents on every case.")
    out = tmp_path / "answer.json"
    argv = [*START[:-2], "--requirements-file", str(src), "--json"]
    result = se([*argv, "--dry-run", "--output", str(out)], home=tmp_path, api=api, env=ENV)
    assert result.code == 0, result.err
    assert json.loads(out.read_text()) == result.json() == {"language": "en", "ratios": {"train": 1}}
    assert se([*argv, "--output", str(out)], home=tmp_path, api=api, env=ENV).code != 0
    assert se([*argv, "--dry-run", "-o", str(src)], home=tmp_path, api=api, env=ENV).code != 0
    assert src.read_text().startswith("Run a comparison") and not api.sent


def test_preview_and_sample_do_not_upload_or_replace_files(tmp_path):
    api = FakeApi({})
    args = [*START, "--sample-dir", "sample", "--output", "preview.json", "--json"]
    def run(*flags):
        return se([*args, *flags], home=tmp_path, cwd=tmp_path, api=api, env=ENV)

    assert run().error()["code"] == "usage"
    assert not (tmp_path / "sample").exists()
    result = run("--dry-run").json()
    assert result["language"] == "zh"
    assert json.loads((tmp_path / "preview.json").read_text()) == result
    sample = tmp_path / "sample/instruction.md"
    assert "整数" in sample.read_text()
    sample.write_text("preserve")
    assert run("--dry-run").error()["code"] == "invalid_input"
    (tmp_path / "preview.json").unlink()
    assert run("--dry-run").error()["code"] == "invalid_input"
    assert sample.read_text() == "preserve"
    assert not api.sent


def test_uploads_overlap_and_retain_input_order(tmp_path):
    import asyncio

    seen = []
    class Parallel(FakeApi):
        def transport(self):
            ready = asyncio.Event()
            async def respond(request):
                if request.url.path.endswith("/materials"):
                    name = request.url.params["filename"]
                    if name == "a":
                        await asyncio.wait_for(ready.wait(), 2)
                    if name == "b":
                        ready.set()
                    seen.append(name)
                    return upload(request)
                return self.handle(request)
            return httpx.MockTransport(respond)

    api = Parallel({"POST /v1/jobs": job_view()})
    args = START.copy()
    for name in "abcde":
        (tmp_path / name).write_text(name)
        args.extend(["--file", str(tmp_path / name)])
    se([*args, "--json"], home=tmp_path, api=api, env=ENV).json()
    assert seen.index("b") < seen.index("a") < seen.index("e")
    assert [item["filename"] for item in json.loads(api.sent[0].content)["materials"]] == list("abcde")

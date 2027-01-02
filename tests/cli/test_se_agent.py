"""Exercise the public CLI, generated models and HTTP requests with a real working directory."""

import hashlib
import io
import tarfile

import httpx
from se_fake import FakeApi, error, eval_run, se


def archive():
    raw = b"Answer with evidence."
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tf:
        entry = tarfile.TarInfo("prompts/main.md")
        entry.size = len(raw)
        tf.addfile(entry, io.BytesIO(raw))
    return buffer.getvalue()


def package(data):
    return httpx.Response(200, content=data, headers={
        "x-archive-sha256": hashlib.sha256(data).hexdigest(), "x-harness-version": "2",
        "x-harness-sha256": "b" * 64, "x-harness-agent": "dsh", "x-workspace-id": "ws_home",
    })


def version_row(number, sha):
    return {
        "workspace_id": "ws_home", "name": "assistant", "version": number, "candidate_id": "e" * 16, "sha256": sha, "agent": "dsh",
        "source": "manual", "message": None, "snapshot_id": None, "publication_id": None, "created_by": "user:alice",
        "created_at": "2026-12-12T00:00:00Z", "created": True,
    }


def test_a_pulled_copy_is_pushed_back_on_top_of_its_version_in_its_own_workspace(tmp_path):
    body = archive()
    api = FakeApi({
        "GET /v1/harnesses/assistant/versions/v2/archive": package(body),
        "POST /v1/harnesses/assistant/versions": [
            httpx.Response(201, json=version_row(3, "e" * 64)),
            error(412, "harness_conflict", latest_version=4, latest_sha256="f" * 64),
        ],
    })
    target = tmp_path / "local"
    pulled = se(["agent", "pull", "assistant@v2", "-o", str(target), "--json"], home=tmp_path, api=api)
    assert pulled.code == 0, pulled.err
    assert pulled.json()["version"] == 2
    (target / "prompts/main.md").write_text("Include sources.", encoding="utf-8")
    push = ["agent", "push", "assistant", str(target), "--json"]
    saved = se(push, home=tmp_path, api=api)
    assert saved.code == 0, saved.err
    assert dict(api.sent[-1].url.params) == {
        "base_workspace_id": "ws_home", "base_version": "2", "base_sha256": "b" * 64, "agent": "dsh",
    }
    # Back to the workspace it was pulled from, with no --workspace.
    assert api.sent[-1].headers["x-workspace-id"] == "ws_home"
    with tarfile.open(fileobj=io.BytesIO(api.sent[-1].content)) as tf:
        assert {e.name for e in tf if e.isfile()} == {"prompts/main.md"}
    stale = se(push, home=tmp_path, api=api)
    assert stale.error()["code"] == "harness_conflict"
    assert api.sent[-1].url.params["base_version"] == "3"
    assert api.sent[-1].url.params["base_sha256"] == "e" * 64
    # Approving an evolved version is Molt's (se evolve accept approve); this has no publish.
    assert se(["agent", "publish", "acc_1"], home=tmp_path, api=api).code == 2


def test_a_run_sends_a_harness_reference_as_written_and_uploads_only_an_existing_directory(tmp_path):
    api = FakeApi({
        "POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued")),
        "POST /v1/harnesses/candidates": [
            {"candidate_id": "c" * 16, "sha256": "c" * 64, "file_count": 1, "top_level": ["CLAUDE.md"], "detected_agent": "claude", "mounted_at": "/opt/bundle"},
            {"candidate_id": "d" * 16, "sha256": "d" * 64, "file_count": 1, "top_level": ["notes.md"], "detected_agent": "unknown", "mounted_at": "/opt/bundle"},
        ],
    })
    run = ["eval", "run", "bench", "-t", "agent", "-s", "train", "--no-wait", "--agent"]
    for ref in ("assistant", "assistant@v3", "e" * 16):
        assert se([*run, ref], home=tmp_path, api=api).code == 0
    # The service resolves the reference, and a named version's agent is the run's.
    assert [(body["harness"], body["agent"]) for body in api.bodies("POST", "/v1/eval-runs")] == [
        ("assistant", {}), ("assistant@v3", {}), ("e" * 16, {}),
    ]
    assert [request.url.path for request in api.sent if "/v1/benchmarks/" not in request.url.path] == ["/v1/eval-runs"] * 3
    # One it does not take is its answer, not the command line's.
    refused = FakeApi({"POST /v1/eval-runs": error(422, "invalid_harness_ref")})
    assert se([*run, "assistant@published", "--json"], home=tmp_path, api=refused).error()["code"] == "invalid_harness_ref"
    assert refused.bodies("POST", "/v1/eval-runs")[0]["harness"] == "assistant@published"
    claude = tmp_path / "claude-harness"
    claude.mkdir()
    (claude / "CLAUDE.md").write_text("Be brief.", encoding="utf-8")
    assert se([*run, str(claude)], home=tmp_path, api=api).code == 0
    assert (api.bodies("POST", "/v1/eval-runs")[-1]["harness"], api.bodies("POST", "/v1/eval-runs")[-1]["agent"]) == ("c" * 16, {"name": "claude"})
    unmarked = tmp_path / "unmarked"
    unmarked.mkdir()
    (unmarked / "notes.md").write_text("no marker", encoding="utf-8")
    refused = se([*run, str(unmarked), "--json"], home=tmp_path, api=api)
    assert (refused.code, refused.error()["code"]) == (2, "usage")
    assert "--harness" in refused.error()["message"]
    sent = len(api.bodies("POST", "/v1/eval-runs"))
    assert se([*run, str(unmarked), "--harness", "codex"], home=tmp_path, api=api).code == 0
    assert api.bodies("POST", "/v1/eval-runs")[sent]["agent"] == {"name": "codex"}


def test_a_dry_run_says_which_harness_is_uploaded_and_which_the_service_resolves(tmp_path):
    api = FakeApi({"GET /v1/benchmarks/bench/tasks": {"benchmark": "bench", "version": 1, "split": "train", "count": 1, "tasks": ["a"]}})
    local = tmp_path / "local"
    local.mkdir()
    named = se(["eval", "run", "bench", "-t", "agent", "-s", "train", "--agent", "assistant@v2", "--dry-run"], home=tmp_path, api=api)
    assert "Agent assistant@v2 (resolved by the service when submitted)" in named.out
    uploaded = se(["eval", "run", "bench", "-t", "agent", "-s", "train", "--agent", str(local), "--dry-run"], home=tmp_path, api=api)
    assert f"Agent {local} (a local path: uploaded as a candidate when submitted)" in uploaded.out
    assert all(request.method == "GET" for request in api.sent)


def test_a_bare_name_is_the_registrys_even_beside_a_pulled_directory_of_that_name(tmp_path):
    # `se agent pull assistant` leaves ./assistant; running with `--agent assistant` still
    # means the registry's latest version, and only `./assistant` uploads the local copy. A notice
    # says so, because the name looks like the directory.
    api = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued"))})
    (tmp_path / "assistant").mkdir()
    (tmp_path / "assistant" / "AGENTS.md").write_text("edited", encoding="utf-8")
    ran = se(["eval", "run", "bench", "-s", "train", "--agent", "assistant", "--no-wait"], home=tmp_path, api=api, cwd=tmp_path)
    assert ran.code == 0, ran.err
    assert api.bodies("POST", "/v1/eval-runs")[0]["harness"] == "assistant"
    assert not api.bodies("POST", "/v1/harnesses/candidates")
    assert "Notice: --agent assistant means the agent assistant in the workspace, not the directory assistant here; to upload the directory, write --agent ./assistant" in ran.err
    as_json = se(["eval", "run", "bench", "-s", "train", "--agent", "assistant", "--no-wait", "--json"], home=tmp_path, api=api, cwd=tmp_path)
    assert [notice["code"] for notice in as_json.notices()] == ["agent_name_not_path"]
    elsewhere = se(["eval", "run", "bench", "-s", "train", "--agent", "assistant", "--no-wait"], home=tmp_path, api=api, cwd=tmp_path / "assistant")
    assert "Notice:" not in elsewhere.err


def test_archive_does_not_overwrite_existing_files_on_digest_mismatch(tmp_path):
    data = archive()
    response = package(data)
    response.headers["x-archive-sha256"] = "f" * 64
    api = FakeApi({"GET /v1/harnesses/assistant/versions/latest/archive": response})
    into = tmp_path / "copy"
    result = se(["agent", "pull", "assistant", "-o", str(into), "--json"], home=tmp_path, api=api)
    assert result.code == 6
    assert not into.exists()

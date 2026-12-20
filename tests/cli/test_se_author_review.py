"""Run the public command through the SDK, including a lost start receipt and human approval."""

import httpx
from se_fake import FakeApi, dropped, error, se
from test_se_author import ENV, JOB, job_view

RID = "a" * 64
REVIEWS = f"/v1/jobs/{JOB}/reviews"
REPORT = f"{REVIEWS}/{RID}"
RESPONSE = {
    "job_id": JOB, "review_id": RID, "revision": 2, "auto": False, "state": "failed", "stale": False, "code": None,
    "tasks": [
        {"task_id": "csv-5", "sha256": "b" * 64, "state": "failed", "strong_score": 0, "weak_score": 1, "target_score": None,
         "flags": ["verifier_bug"], "suggestions": ["核对列号"], "reason": "判分器取错列", "code": None, "reused": False},
    ],
}


def test_paid_review_receipt_then_apply_selected_changes(tmp_path):
    api = FakeApi({
        f"GET {REVIEWS}": {"job_id": JOB, "revision": 2, "task_count": 8, "review_id": None, "new_trials": 2, "checker_batches": 1, "plan_digest": "plan-1"},
        f"POST {REVIEWS}": [dropped, httpx.Response(202, json=RESPONSE), error(409, "review_plan_changed")],
        f"GET {REPORT}": RESPONSE,
        f"POST {REPORT}/comments": httpx.Response(202, json={"comment_ids": ["fb-one"]}),
        f"POST {REPORT}/cancel": {**RESPONSE, "state": "cancelled"},
    })

    def run(command, *args):
        return se(["benchmark", "author", "review", command, JOB, *args, "--json"], home=tmp_path, env=ENV, api=api)

    preview = run("preview")
    assert (preview.json()["new_trials"], preview.json()["plan_digest"]) == (2, "plan-1")
    assert [r.method for r in api.sent] == ["GET"]
    # A review starts the plan the preview estimated, and nothing without one.
    assert run("start").code == 2
    lost = run("start", "--plan", "plan-1")
    assert (lost.code, lost.error()["code"], bool(lost.error()["hint"])) == (5, "connection_failed", True)
    assert run("start", "--plan", "plan-1").json() == RESPONSE
    assert api.bodies("POST", REVIEWS) == [{"request_id": lost.error()["review_request_id"], "plan_digest": "plan-1"}] * 2
    assert run("start", "--plan", "plan-0").error()["code"] == "review_plan_changed"
    assert run("cancel", RID).json()["state"] == "cancelled"
    assert run("show", RID).json()["tasks"][0]["strong_score"] == 0
    assert run("apply", RID, "--task", "csv-5", "--comment", "保留顺序").json() == {"comment_ids": ["fb-one"]}
    assert api.bodies("POST", REPORT + "/comments") == [{"task_ids": ["csv-5"], "comment": "保留顺序"}]
    assert {r.url.host for r in api.sent} == {"author.test"}
    api.routes[f"POST {REPORT}/comments"] = error(409, "review_stale")
    assert run("apply", RID, "--task", "csv-5").error()["code"] == "review_stale"
    # A report AutoBench answers without a field the contract requires is its fault, never se's.
    api.routes[f"GET {REPORT}"] = {key: value for key, value in RESPONSE.items() if key != "review_id"}
    broken = run("show", RID)
    assert (broken.code, broken.error()["code"]) == (5, "invalid_response")


def test_review_show_gives_the_console_page_where_a_member_waives_and_there_is_no_waive_command(tmp_path):
    api = FakeApi({f"GET {REPORT}": RESPONSE})
    env = ENV | {"SE_CONSOLE": "https://console.test"}
    shown = se(["benchmark", "author", "review", "show", JOB, RID], home=tmp_path, env=env, api=api)
    assert shown.code == 0, shown.err
    assert f"console: https://console.test/console/benchmarks/jobs/{JOB}" in shown.out.replace("console and gives the reason there: ", "console: ")
    as_json = se(["benchmark", "author", "review", "show", JOB, RID, "--json"], home=tmp_path, env=env, api=api).json()
    assert as_json["console_url"] == f"https://console.test/console/benchmarks/jobs/{JOB}" and as_json["review_id"] == RID
    unset = se(["benchmark", "author", "review", "show", JOB, RID, "--json"], home=tmp_path, env=ENV, api=api).json()
    assert (unset["console_url"], unset["console_path"]) == (None, f"/console/benchmarks/jobs/{JOB}")
    gone = se(["benchmark", "author", "review", "waive", JOB, RID, "--task", "csv-5", "--json"], home=tmp_path, env=env, api=api)
    assert (gone.code, gone.error()["code"]) == (2, "usage")


def test_a_comment_names_its_task_and_the_listing_shows_the_agent_s_reply(tmp_path):
    comments = {"comments": [
        {"id": "fb-1", "source": "human", "scope": "task", "task_id": "csv-5", "author": "human", "content": "修正列号", "severity": "suggestion",
         "queue_status": "dispatched", "resolved": True, "resolution": "改成按表头取列", "resolved_in_revision": 3,
         "created_at": "2026-12-12T00:00:00Z", "resolved_at": "2026-12-12T01:00:00Z"},
        {"id": "fb-2", "source": "eval_infra", "scope": "task", "task_id": "csv-6", "author": "eval_infra", "content": "Automatic task check failed",
         "severity": "blocker", "queue_status": "queued", "resolved": False, "resolution": None, "resolved_in_revision": None,
         "created_at": "2026-12-12T00:00:00Z", "resolved_at": None},
    ]}
    api = FakeApi({f"POST /v1/jobs/{JOB}/comments": job_view("ready"), f"GET /v1/jobs/{JOB}/comments": comments})
    assert se(["benchmark", "author", "feedback", JOB, "修正列号", "--task", "csv-5"], home=tmp_path, env=ENV, api=api).code == 0
    [body] = api.bodies("POST", f"/v1/jobs/{JOB}/comments")
    assert body == {"content": "修正列号", "task_id": "csv-5", "immediate": False}
    assert se(["benchmark", "author", "feedback", JOB, "x", "--criterion", "y"], home=tmp_path, env=ENV, api=api).code == 2
    listed = se(["benchmark", "author", "comments", JOB, "--open"], home=tmp_path, env=ENV, api=api)
    assert listed.code == 0, listed.err
    assert "  Reply: 改成按表头取列" in listed.out.splitlines()
    assert api.sent[-1].url.params["unresolved_only"] == "true"

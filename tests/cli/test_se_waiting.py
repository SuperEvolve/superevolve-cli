import httpx
from se_fake import (
    FakeApi,
    acceptance,
    benchmark_dir,
    check_view,
    dropped,
    error,
    eval_run,
    se,
    version,
)

# A reading the client gave up on after its three tries: the wait reads again after it.
OUTAGE = [dropped] * 3


def test_run_waits_through_dropped_connections_and_a_gateway_error(tmp_path):
    readings = [eval_run(), *OUTAGE, *OUTAGE, error(503, "eval_unavailable"), eval_run(state="finished", settled=True, finished=2, mean=1.0)]
    api = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued")), "GET /v1/eval-runs/evr_1": readings})
    ran = se(["eval", "run", "bench", "-t", "nop", "-s", "train", "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.json()["eval_run"]["state"]) == (0, "finished"), ran.err
    # The run was started once; only the reads were tried again.
    assert [request.method for request in api.sent].count("POST") == 1


def test_a_wait_that_gives_up_names_the_run_and_how_to_wait_again(tmp_path):
    api = FakeApi({"POST /v1/eval-runs": httpx.Response(202, json=eval_run(state="queued")), "GET /v1/eval-runs/evr_1": [eval_run(), dropped]})
    ran = se(["eval", "run", "bench", "-t", "nop", "-s", "train", "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.out) == (5, "")
    failure = ran.error()
    assert (failure["code"], failure["eval_run_id"], failure["resume"]) == ("connection_failed", "evr_1", ["se eval status evr_1 --watch"])
    assert [request.method for request in api.sent].count("POST") == 1
    watched = se(["eval", "status", "evr_1", "--watch"], home=tmp_path, api=FakeApi({"GET /v1/eval-runs/evr_1": [eval_run(), dropped]}))
    assert watched.code == 5 and "run evr_1 goes on in the cloud" in watched.err and "To wait again: se eval status evr_1 --watch" in watched.err
    # A refusal is not something to wait out: no hint to watch again.
    gone = se(["eval", "status", "evr_1", "--watch", "--json"], home=tmp_path, api=FakeApi({"GET /v1/eval-runs/evr_1": [eval_run(), error(404, "run_not_found")]}))
    assert (gone.code, gone.error()["code"], "resume" in gone.error()) == (4, "run_not_found", False)


def test_check_that_gives_up_names_both_runs(tmp_path):
    directory = benchmark_dir(tmp_path / "my-bench")
    started = {"check_id": "chk_1", "tasks": ["task-1", "task-2"], "without_solution": [], "nop": eval_run("evr_nop", state="queued"), "oracle": eval_run("evr_oracle", state="queued")}
    api = FakeApi({"POST /v1/checks": httpx.Response(202, json=started), "GET /v1/eval-runs/evr_nop": dropped})
    failure = se(["benchmark", "check", str(directory), "--json"], home=tmp_path, api=api).error()
    assert (failure["code"], failure["nop_run"], failure["oracle_run"]) == ("connection_failed", "evr_nop", "evr_oracle")
    assert failure["resume"] == ["se eval status evr_nop --watch", "se eval status evr_oracle --watch"]

    settled = {f"GET /v1/eval-runs/{run_id}": [*OUTAGE, eval_run(run_id, state="finished", settled=True, finished=2)] for run_id in ("evr_nop", "evr_oracle")}
    api = FakeApi({"POST /v1/checks": httpx.Response(202, json=started), **settled, "GET /v1/checks/chk_1": check_view([("task-1", "passed"), ("task-2", "passed")])})
    ran = se(["benchmark", "check", str(directory), "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.json()["passed"]) == (0, True), ran.err


def test_accept_show_watch_reads_through_a_drop_and_says_how_to_wait_again(tmp_path):
    api = FakeApi({"GET /molt/v1/acceptances/acc_1": [acceptance("evaluating"), *OUTAGE, acceptance("pending", 0.7, 0.6)]})
    ran = se(["evolve", "accept", "show", "acc_1", "--watch", "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.json()["acceptance"]["state"]) == (0, "pending"), ran.err
    gave_up = se(["evolve", "accept", "show", "acc_1", "--watch", "--json"], home=tmp_path, api=FakeApi({"GET /molt/v1/acceptances/acc_1": [acceptance("evaluating"), dropped]}))
    assert (gave_up.code, gave_up.error()["acceptance_id"], gave_up.error()["resume"]) == (5, "acc_1", ["se evolve accept show acc_1 --watch"])


def test_push_waits_through_a_drop_while_the_service_checks_and_says_to_run_it_again_when_it_gives_up(tmp_path):
    directory = benchmark_dir(tmp_path / "my-bench")
    begun = {"POST /v1/datasets/uploads": {"upload_id": "up_1", "state": "processing"}}
    api = FakeApi({**begun, "GET /v1/datasets/uploads/up_1": [*OUTAGE, {"upload_id": "up_1", "state": "ready", "result": version()}]})
    ran = se(["benchmark", "push", str(directory), "--version", "0.1.0", "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.json()["upload"]["state"]) == (0, "ready"), ran.err
    gave_up = se(["benchmark", "push", str(directory), "--version", "0.1.0"], home=tmp_path, api=FakeApi({**begun, "GET /v1/datasets/uploads/up_1": dropped}))
    assert gave_up.code == 5 and "run the same se benchmark push again to go on" in gave_up.err

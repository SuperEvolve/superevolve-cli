import hashlib
import json
import re
import shlex

import httpx
import pytest
from se_fake import FakeApi, acceptance, benchmark, dropped, error, se

from superevolve.cli import build_parser
from superevolve.commands.evolve import _continue_command

CATALOG = {"defaults": {"dsh_runtime": "dsh-0.2.2", "runtime": "default"},
           "models": [{"id": "ark/a", "provider": "ark", "model": "a", "wires": ["responses", "chat"], "is_default": True},
                      {"id": "ark/b", "provider": "ark", "model": "b", "wires": ["anthropic"], "is_default": False}]}
SCENARIO = {"workspace_id": "ws_test", "id": "sc_1", "agent": "dsh", "runtime": "dsh-0.2.2", "model": "ark/a", "allowed_models": ["ark/a"], "name": "客服助手", "benchmark": "bench", "head_snapshot_id": "snap_1", "active_snapshot_id": "snap_1",
            "objectives": ["score"], "activation_rule": {"mode": "manual_review"},
            "created_at": "2026-12-05T00:00:00Z", "updated_at": "2026-12-05T00:00:00Z"}


def progress(step=0, proposals_done=0, phase="queued", trials_done=0, max_proposals=5, max_trials=100, message=""):
    """molt's progress of a run: current step, proposals validated, phase, and train trials sent so far."""
    return {"current_step": step, "proposals_done": proposals_done, "max_proposals": max_proposals, "phase": phase,
            "trials_done": trials_done, "max_trials": max_trials, "active_eval_run_ids": [], "active_nodes": [],
            "best_train_score": None, "best_train_objectives": {}, "champion_dev_score": None,
            "champion_dev_objectives": {}, "pareto_frontier_size": 1, "message": message,
            "updated_at": "2026-12-05T00:00:00Z"}


def spent(proposals=0, trials=0):
    """What a run spent: molt adds validated proposals and train trials when a step ends."""
    return {"proposals": proposals, "trials": trials}


RUN = {"id": "run_1", "mode": "standard", "scenario_id": "sc_1", "benchmark": "bnv_" + "1" * 32, "status": "pending",
       "budget": {"max_proposals": 5, "max_trials": 100},
       "spent": spent(), "progress": progress(), "session_id": None}


def cells(line):
    """A table row's cells, as the plain layout writes them: two spaces or more apart."""
    return re.split(r"\s{2,}", line.strip())


def evolve_api(scenarios, catalog=None):
    return FakeApi({
        "GET /v1/models": CATALOG,
        "GET /molt/v1/scenarios": {"scenarios": scenarios},
        "GET /molt/v1/scenarios/{scenario_id}": SCENARIO,
        "GET /v1/benchmarks": {"benchmarks": [benchmark(runtime="dsh-0.2.2")] if catalog is None else catalog},
        "POST /molt/v1/scenarios": httpx.Response(201, json={"scenario": SCENARIO}),
        "POST /molt/v1/evolve-runs": httpx.Response(201, json={"run": RUN}),
    })


def test_evolve_start_creates_the_scenario_as_the_console_does_then_starts_a_run(tmp_path):
    (tmp_path / "prompt.md").write_text("你是一位耐心的客服。")
    api = evolve_api([])
    ran = se(["evolve", "start", "--benchmark", "bench", "--name", "客服助手", "--effort", "fast", "--prompt-file", "prompt.md",
              "--objectives", "score,model_credits,first_response_sec", "--max-proposals", "6", "--max-trials", "120", "--json"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    assert api.bodies("POST", "/molt/v1/scenarios") == [{
        "name": "客服助手", "benchmark": "bench", "agent": "dsh", "runtime": "dsh-0.2.2", "model": "ark/a",
        "seed_files": {"manifest.yaml": "name: seed\ndsh_bundles: []\n", "prompts/main.md": "你是一位耐心的客服。\n"},
        "activation_rule": {"mode": "manual_review"},
        "objectives": ["score", "model_credits", "first_response_sec"]}]
    assert api.bodies("POST", "/molt/v1/evolve-runs") == [{
        "scenario_id": "sc_1",
        "effort": "fast",
        "budget": {"max_proposals": 6, "max_trials": 120}}]
    assert (ran.json()["scenario_created"], ran.json()["evolve_run"]["id"]) == (True, "run_1")
    bad_obj = se(["evolve", "start", "--benchmark", "bench", "--name", "客服助手", "--effort", "fast", "--objectives", "score,invalid metric", "--json"], home=tmp_path, api=api)
    assert (bad_obj.code, bad_obj.error()["code"]) == (2, "usage")


def test_judge_is_chosen_on_creation_and_preserved_for_evolution_and_acceptance(tmp_path):
    api = evolve_api([])
    scenario = {**SCENARIO, "judge_model": "ark/b"}
    api.routes.update({
        "POST /molt/v1/scenarios": httpx.Response(201, json={"scenario": scenario}),
        "GET /molt/v1/evolve-runs/run_1": {**RUN, "judge_model": "ark/b"},
        "GET /molt/v1/acceptances/acc_1": acceptance("pending", 0.8, 0.7, judge_model="ark/b"),
    })
    create = ["evolve", "start", "--benchmark", "bench", "--name", "客服助手", "--effort", "fast", "--judge-model"]
    assert se([*create, "bridge/x", "--json"], home=tmp_path, api=api).error()["code"] == "model_unavailable"
    ran = se([*create, "ark/b"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    body, = api.bodies("POST", "/molt/v1/scenarios")
    assert (body["judge_model"], body["model"]) == ("ark/b", "ark/a")
    for result in [ran, se(["evolve", "status", "run_1"], home=tmp_path, api=api), se(["evolve", "accept", "show", "acc_1"], home=tmp_path, api=api)]:
        assert "Selected judge model: ark/b" in result.out, result.err
    api.routes["GET /molt/v1/scenarios"] = {"scenarios": [scenario]}
    assert se([*create, "ark/a", "--json"], home=tmp_path, api=api).error()["code"] == "scenario_exists"
    retry = ["evolve", "start", "--scenario", "sc_1", "--effort", "fast", "--judge-model", "ark/a", "--json"]
    assert se(retry, home=tmp_path, api=api).error()["code"] == "usage"
    assert api.bodies("POST", "/molt/v1/evolve-runs") == [{"scenario_id": "sc_1", "effort": "fast"}]


def test_missing_judge_receipt_stops_before_paid_evolution(tmp_path):
    api = evolve_api([])
    ran = se(["evolve", "start", "--benchmark", "bench", "--name", "客服助手", "--effort", "fast", "--judge-model", "ark/b", "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.error()["code"], ran.error()["scenario_id"]) == (4, "judge_model_mismatch", "sc_1")
    assert not api.bodies("POST", "/molt/v1/evolve-runs")


def test_training_only_project_uses_the_selected_agent_and_gateway_pool(tmp_path):
    requests = evolve_api([], [benchmark(splits={"train": 8}, holdout=[])])
    requests.routes["POST /molt/v1/evolve-runs"] = httpx.Response(201, json={"run": {**RUN, "mode": "train_only"}})
    def create(request):
        return httpx.Response(201, json={"scenario": {**SCENARIO, **json.loads(request.content)}})
    requests.routes["POST /molt/v1/scenarios"] = create
    seed = tmp_path / "starter"
    seed.mkdir()
    (seed / "agent.py").write_text("import sys")
    args = ["evolve", "start", "--benchmark", "bench", "--name", "agent", "--effort", "fast", "--driver", "custom",
            "--entrypoint", "agent.py", "--agent-dir", "starter", "--model", "ark/b", "--allowed-models", "ark/a,ark/b",
            "--objectives", "accuracy,metrics.latency", "--json"]
    ran = se(args, home=tmp_path, api=requests)
    assert ran.code == 0, ran.err
    scenario, = requests.bodies("POST", "/molt/v1/scenarios")
    assert (scenario["agent"], scenario["model"], "runtime" in scenario) == ("custom", "ark/b", False)
    assert scenario["allowed_models"] == ["ark/a", "ark/b"]
    assert scenario["adapter_spec"] == {"entrypoint": "agent.py"}
    assert scenario["seed_files"] == {"agent.py": "import sys"}
    assert scenario["objectives"] == ["accuracy", "metrics.latency"]
    assert ran.json()["evolve_run"]["mode"] == "train_only"
    (seed / "outside").symlink_to(tmp_path / "unshared")
    rejected = se(args, home=tmp_path, api=requests)
    assert rejected.error()["code"] == "invalid_input"
    assert len(requests.bodies("POST", "/molt/v1/evolve-runs")) == 1


def test_a_users_own_harness_is_sent_without_a_driver_for_molt_to_read_from_it(tmp_path):
    api = evolve_api([], [benchmark(splits={"train": 8}, holdout=[])])
    api.routes["POST /molt/v1/evolve-runs"] = httpx.Response(201, json={"run": {**RUN, "mode": "train_only"}})
    mine = tmp_path / "mine"
    (mine / ".claude" / "agents").mkdir(parents=True)
    (mine / "CLAUDE.md").write_text("Rules.")
    (mine / ".claude" / "agents" / "critic.md").write_text("Critique.")
    ran = se(["evolve", "start", "--benchmark", "bench", "--name", "mine", "--effort", "fast", "--agent-dir", "mine", "--json"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    scenario, = api.bodies("POST", "/molt/v1/scenarios")
    assert "agent" not in scenario and "runtime" not in scenario
    assert set(scenario["seed_files"]) == {"CLAUDE.md", ".claude/agents/critic.md"}


def test_evolve_start_goes_on_with_the_scenario_of_that_name_and_benchmark(tmp_path):
    api = evolve_api([SCENARIO, {**SCENARIO, "id": "sc_other", "benchmark": "other"}])
    ran = se(["evolve", "start", "--benchmark", "bench", "--name", "客服助手", "--effort", "balanced", "--objective", "少答非所问", "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.json()["scenario_created"]) == (0, False)
    assert api.bodies("POST", "/molt/v1/scenarios") == []
    assert api.bodies("POST", "/molt/v1/evolve-runs") == [{"scenario_id": "sc_1", "effort": "balanced", "objective": "少答非所问"}]
    # What only a creation takes, or other objectives, is refused with the scenario to start on.
    (tmp_path / "prompt.md").write_text("x")
    for more in (["--prompt-file", "prompt.md"], ["--objectives", "score,model_credits,first_response_sec"]):
        taken = se(["evolve", "start", "--benchmark", "bench", "--name", "客服助手", "--effort", "balanced", *more, "--json"], home=tmp_path, api=api)
        assert (taken.code, taken.error()["code"], taken.error()["scenario_id"]) == (4, "scenario_exists", "sc_1")
    assert api.bodies("POST", "/molt/v1/scenarios") == [] and len(api.bodies("POST", "/molt/v1/evolve-runs")) == 1
    twice = evolve_api([SCENARIO, {**SCENARIO, "id": "sc_2"}])
    assert se(["evolve", "start", "--benchmark", "bench", "--name", "客服助手", "--effort", "fast", "--json"], home=tmp_path, api=twice).error()["code"] == "scenario_ambiguous"


def test_the_command_a_taken_name_gives_starts_the_same_evolution_on_the_scenario():
    words = ["evolve", "start", "--benchmark", "bench", "--name", "客服助手", "--effort", "deep", "--model", "ark/b", "--max-trials", "80",
             "--objective", "少答 '非所问'", "--request-id", "req-1", "--workspace", "ws_a", "--prompt-file", "prompt.md"]
    command = _continue_command(build_parser().parse_args(words), "sc_1")
    program, *argv = shlex.split(command)
    resumed = build_parser().parse_args(argv)
    assert program == "se"
    assert (resumed.scenario, resumed.effort, resumed.model, resumed.max_trials, resumed.max_proposals, resumed.objective, resumed.request_id, resumed.workspace) == (
        "sc_1", "deep", "ark/b", 80, None, "少答 '非所问'", "req-1", "ws_a")
    assert (resumed.benchmark, resumed.name, resumed.prompt_file) == (None, None, None)


def test_evolve_start_refuses_a_benchmark_an_evolution_cannot_use_before_creating_anything(tmp_path):
    for catalog, code in (([benchmark(splits={"train": 2, "test": 1})], "splits_missing"), ([benchmark(splits={"train": 2, "dev": 0, "test": 1})], "splits_missing"), ([benchmark(holdout=["dev", "test"])], "holdout_mismatch"), ([], "benchmark_not_found")):
        api = evolve_api([], catalog)
        ran = se(["evolve", "start", "--benchmark", "bench", "--name", "n", "--effort", "fast", "--json"], home=tmp_path, api=api)
        assert (ran.code, ran.error()["code"], api.bodies("POST", "/molt/v1/scenarios")) == (4, code, [])
    assert se(["evolve", "start", "--name", "n", "--effort", "fast", "--json"], home=tmp_path).code == 2


def test_evolve_status_cancel_versions_and_list(tmp_path):
    # molt's lineage of a scenario run on two benchmark versions: the seed (not scored, on the
    # scenario's benchmark), its package scored on V1 by the first run, a candidate on V1, and the
    # package in use scored again on V2, which molt made the version in use. One frontier per version.
    v1, v2 = "bnv_" + "1" * 32, "bnv_" + "2" * 32
    lineage = {"head_snapshot_id": "snap_4", "active_snapshot_id": "snap_4",
               "objectives": ["score", "model_credits"], "pareto_snapshot_ids": ["snap_2", "snap_3", "snap_4"],
               "candidates": [{"id": "c1"}, {"id": "c2"}, {"id": "c3"}, {"id": "c4"}],
               "snapshots": [
                   {"model": "ark/a", "id": "snap_1", "commit_number": 1, "benchmark": "bench", "primary_score": None, "objective_values": {}, "reason": "initial seed snapshot"},
                   {"model": "ark/a", "id": "snap_2", "commit_number": 2, "benchmark": v1, "primary_score": 0.61, "objective_values": {"score": 0.61, "model_credits": 0.012}},
                   {"model": "ark/a", "id": "snap_3", "commit_number": 3, "benchmark": v1, "primary_score": 0.7, "objective_values": {"score": 0.7, "model_credits": 0.025}, "reason": "better"},
                   {"model": "ark/a", "id": "snap_4", "commit_number": 4, "benchmark": v2, "primary_score": 0.55, "objective_values": {"score": 0.55, "model_credits": 0.012}},
               ]}
    going = {**RUN, "status": "running", "spent": spent(1, 20), "progress": progress(2, 1, "evaluating_train", 24)}
    api = FakeApi({"GET /molt/v1/evolve-runs/run_1": going,
                   "POST /molt/v1/evolve-runs/run_1/cancel": {**RUN, "status": "cancelled"}, "GET /molt/v1/scenarios/sc_1/lineage": lineage,
                   "GET /molt/v1/scenarios": {"scenarios": [SCENARIO]}})
    assert se(["evolve", "status", "run_1"], home=tmp_path, api=api).out.startswith("Evolve run run_1  running  proposals 1 / 5 · trying changes on train\n")
    assert se(["evolve", "cancel", "run_1", "-q"], home=tmp_path, api=api).out == "cancelled\n"
    versions = se(["evolve", "versions", "sc_1"], home=tmp_path, api=api).out.splitlines()
    assert cells(versions[0]) == ["#", "Version", "Benchmark", "Dev score", "Objectives", "Time", "Reason"]
    assert cells(versions[1])[:6] == ["#4", "snap_4", v2, "0.550", "score=0.550, model_credits=0.012 credits", "active, latest, Pareto front"]
    assert cells(versions[2])[:6] == ["#3", "snap_3", v1, "0.700", "score=0.700, model_credits=0.025 credits", "Pareto front"]
    assert cells(versions[3])[:6] == ["#2", "snap_2", v1, "0.610", "score=0.610, model_credits=0.012 credits", "Pareto front"]
    assert cells(versions[4])[:4] == ["#1", "snap_1", "bench", "-"]
    assert "initial seed snapshot" in versions[4]
    assert "4 changes proposed. Scores compare only within one benchmark version" in versions[5]
    assert se(["evolve", "list"], home=tmp_path, api=api).out == "Scenario  Name      Benchmark  Active\nsc_1      客服助手  bench      snap_1\n"


# The console says a run in these words (its own tests have the same cases): the
# sentence, then the line under the progress on its card.
SAID = [
    # The first step scores the starting version on the run's benchmark version, nothing scored on it yet.
    ({"status": "running", "spent": spent(0, 0), "progress": progress(1, 0, "certifying_baseline", 0)},
     ["proposals 0 / 5 · scoring the starting version on this run's benchmark version", "Sent 0 / 100 train trials so far (running ones included)"]),
    # Going on: proposals validated so far and train trials sent so far (including active ones).
    ({"status": "running", "spent": spent(1, 20), "progress": progress(2, 1, "evaluating_train", 24)},
     ["proposals 1 / 5 · trying changes on train", "Sent 24 / 100 train trials so far (running ones included)"]),
    # A step finished and the next is queued: nothing said of in-step trials while queued.
    ({"status": "running", "spent": spent(1, 20), "progress": progress(1, 1, "queued", 20, message="Queued step 2")},
     ["proposals 1 / 5 · waiting to start"]),
    # Step 2 failed and is queued to be tried again: molt marks Retrying in progress.message.
    ({"status": "running", "spent": spent(1, 20), "progress": progress(2, 1, "queued", 24, message="Retrying step 2 after RuntimeError")},
     ["proposals 1 / 5 · this step failed and is queued to run again"]),
    ({"status": "paused", "spent": spent(1, 20), "progress": progress(2, 2, "certifying_dev", 23)},
     ["proposals 2 / 5 · paused", "Sent 23 / 100 train trials so far (running ones included)"]),
    # Default progress before the first step claims the job.
    ({"status": "running", "spent": spent(2, 40), "progress": progress()},
     ["proposals 2 / 5 · waiting to start"]),
    ({"status": "completed", "spent": spent(5, 60), "progress": progress(5, 5, "completed", 60)},
     ["proposals validated 5 / 5", "Sent 60 / 100 train trials in all"]),
    # Completed before max_proposals because train trials reached max_trials.
    ({"status": "completed", "spent": spent(2, 100), "progress": progress(2, 2, "completed", 100)},
     ["proposals validated 2 / 5", "Sent 100 / 100 train trials in all; the train trial limit was reached before the proposal limit (5)"]),
    # Completed before max_proposals because the method converged early without exhausting train trials.
    ({"status": "completed", "spent": spent(2, 45), "progress": progress(3, 2, "completed", 45)},
     ["proposals validated 2 / 5", "Sent 45 / 100 train trials in all and converged early, below the proposal limit (5)"]),
    ({"status": "failed", "spent": spent(1, 20), "progress": progress(2, 1, "failed", 24), "error": "RuntimeError: boom"},
     ["proposals validated 1 / 5  RuntimeError: boom", "Sent 20 / 100 train trials in all"]),
    ({"status": "cancelled", "spent": spent(1, 25), "progress": progress(2, 1, "cancelled", 25)},
     ["proposals validated 1 / 5", "Sent 25 / 100 train trials in all"]),
]


@pytest.mark.parametrize(("run", "said"), SAID)
def test_evolve_status_says_a_run_as_the_console_does(tmp_path, run, said):
    lines = se(["evolve", "status", "run_1"], home=tmp_path, api=FakeApi({"GET /molt/v1/evolve-runs/run_1": {**RUN, **run}})).out.splitlines()
    assert lines[:len(said)] == [f"Evolve run run_1  {run['status']}  {said[0]}", *(f"  {line}" for line in said[1:])]
    assert lines[len(said)].startswith("  Scenario sc_1")


def test_accept_show_says_each_state_with_both_test_scores_and_the_delta(tmp_path):
    expected = {"evaluating": "the new and active versions each run once", "pending": "waiting for approval", "approved": "the new version is in use",
                "rejected": "the new version was turned down", "failed": "the evaluation failed"}
    for state, label in expected.items():
        scored = state in ("pending", "approved")
        answer = acceptance(state, 0.712 if scored else None, 0.65 if scored else None, error="molt: evaluation failed" if state == "failed" else None)
        ran = se(["evolve", "accept", "show", "acc_1"], home=tmp_path, api=FakeApi({"GET /molt/v1/acceptances/acc_1": answer}))
        assert ran.code == 0 and f"{state} ({label}" in ran.out, ran.out
        if scored:
            assert "New version     snap_new  0.712" in ran.out and "Active version  snap_old  0.650" in ran.out and "Delta           +0.062" in ran.out
        else:
            assert "Delta           -" in ran.out
    assert "Why it failed: molt: evaluation failed" in se(["evolve", "accept", "show", "acc_1"], home=tmp_path, api=FakeApi({"GET /molt/v1/acceptances/acc_1": acceptance("failed", error="molt: evaluation failed")})).out


def test_accept_show_waits_until_the_evaluations_end(tmp_path):
    api = FakeApi({"GET /molt/v1/acceptances/acc_1": [acceptance("evaluating"), acceptance("evaluating"), acceptance("pending", 0.7, 0.6)]})
    ran = se(["evolve", "accept", "show", "acc_1", "--watch", "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.json()["acceptance"]["state"], len(api.sent)) == (0, "pending", 3)
    failed = se(["evolve", "accept", "show", "acc_1", "--watch"], home=tmp_path, api=FakeApi({"GET /molt/v1/acceptances/acc_1": acceptance("failed")}))
    assert failed.code == 1


def test_approving_with_a_key_a_member_made_approves_the_keys_own_submission(tmp_path):
    decided = acceptance("approved", 0.7, 0.6, submitted_by="api_key:key_1", decided_by="api_key:key_1", decided_at="2026-12-07T01:02:03Z", note="higher on test")
    api = FakeApi({"GET /molt/v1/acceptances/acc_1": acceptance("pending", 0.7, 0.6, submitted_by="api_key:key_1"), "POST /molt/v1/acceptances/acc_1/approve": decided})
    ran = se(["evolve", "accept", "approve", "acc_1", "--note", "higher on test"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    assert "approved (the new version is in use)" in ran.out and "Decided by api_key:key_1 at" in ran.out and "Note: higher on test" in ran.out
    assert api.bodies("POST", "/molt/v1/acceptances/acc_1/approve") == [{"note": "higher on test"}]
    assert se(["evolve", "accept", "approve", "acc_1", "--json"], home=tmp_path, api=api).json()["acceptance"]["decided_by"] == "api_key:key_1"
    assert api.bodies("POST", "/molt/v1/acceptances/acc_1/approve")[-1] == {}


def test_a_key_the_platform_made_is_refused_approving_and_se_points_to_the_console(tmp_path):
    message = "approving a new version takes a member signed in, or an account API key a member made in the console's settings; this key was made by the platform"
    api = FakeApi({"GET /molt/v1/acceptances/acc_1": acceptance("pending", 0.7, 0.6), "POST /molt/v1/acceptances/acc_1/approve": error(403, "member_key_required", message)})
    ran = se(["evolve", "accept", "approve", "acc_1", "--json"], home=tmp_path, api=api)
    refused = ran.error()
    assert (ran.code, refused["code"], refused["message"], refused["console_path"], refused["console_url"]) == (
        4, "member_key_required", message, "/console/evolve/sc_1/acceptances/acc_1", None)
    assert "platform" not in refused["hint"] and "no permission to approve versions" in refused["hint"]
    linked = se(["evolve", "accept", "approve", "acc_1"], home=tmp_path, api=api, env={"SE_API": "https://api.test", "SE_KEY": "se_sandbox", "SE_CONSOLE": "https://console.test"})
    assert message in linked.err and "https://console.test/console/evolve/sc_1/acceptances/acc_1" in linked.err
    assert [request.method for request in api.sent].count("POST") == 2
    # A key may submit; one limited to splits without test is refused, and that is no console matter.
    submit = FakeApi({"POST /molt/v1/scenarios/sc_1/acceptances": error(403, "forbidden", "this key may not use test")})
    refused = se(["evolve", "accept", "submit", "sc_1", "--json"], home=tmp_path, api=submit)
    assert (refused.code, refused.error()["code"], "console_path" in refused.error()) == (4, "forbidden", False)
    stale = FakeApi({"GET /molt/v1/acceptances/acc_1": acceptance("pending"), "POST /molt/v1/acceptances/acc_1/approve": error(409, "acceptance_stale")})
    assert "console_path" not in se(["evolve", "accept", "approve", "acc_1", "--json"], home=tmp_path, api=stale).error()


def test_evolve_activate_switches_the_version_in_use_back_and_a_minted_key_is_refused(tmp_path):
    api = FakeApi({"POST /molt/v1/scenarios/sc_1/activate": {**SCENARIO, "active_snapshot_id": "snap_0"}})
    ran = se(["evolve", "activate", "sc_1", "--snapshot", "snap_0"], home=tmp_path, api=api)
    assert (ran.code, ran.out) == (0, "Scenario 客服助手 (sc_1) now uses snap_0\n"), ran.err
    assert api.bodies("POST", "/molt/v1/scenarios/sc_1/activate") == [{"snapshot_id": "snap_0"}]
    assert se(["evolve", "activate", "sc_1", "--json"], home=tmp_path, api=api).code == 2
    minted = FakeApi({"POST /molt/v1/scenarios/sc_1/activate": error(403, "member_key_required", "switching the version in use takes a member")})
    refused = se(["evolve", "activate", "sc_1", "--snapshot", "snap_0", "--json"], home=tmp_path, api=minted).error()
    assert (refused["code"], refused["console_path"]) == ("member_key_required", "/console/evolve/sc_1")
    assert "cannot switch versions" in refused["hint"]
    unapproved = FakeApi({"POST /molt/v1/scenarios/sc_1/activate": error(409, "acceptance_required", "submit it and approve it")})
    other = se(["evolve", "activate", "sc_1", "--snapshot", "snap_9", "--json"], home=tmp_path, api=unapproved)
    assert (other.code, other.error()["code"], "console_path" in other.error()) == (4, "acceptance_required", False)


def test_submit_reject_and_list_send_what_the_contract_takes(tmp_path):
    api = FakeApi({"POST /molt/v1/scenarios/sc_1/acceptances": httpx.Response(201, json=acceptance("evaluating")),
                   "GET /molt/v1/acceptances/acc_1": acceptance("pending", 0.7, 0.6),
                   "POST /molt/v1/acceptances/acc_1/reject": acceptance("rejected", 0.7, 0.6, note="worse on refunds"),
                   "GET /molt/v1/scenarios/sc_1/acceptances": {"acceptances": [acceptance("pending", 0.7, 0.6)]}})
    submitted = se(["evolve", "accept", "submit", "sc_1", "--snapshot", "snap_new"], home=tmp_path, api=api)
    assert submitted.code == 0 and "se evolve accept show acc_" in submitted.out
    assert api.bodies("POST", "/molt/v1/scenarios/sc_1/acceptances") == [{"snapshot_id": "snap_new"}]
    assert se(["evolve", "accept", "reject", "acc_1", "--json"], home=tmp_path, api=api).code == 2
    rejected = se(["evolve", "accept", "reject", "acc_1", "--note", "worse on refunds"], home=tmp_path, api=api)
    assert rejected.code == 0 and "Note: worse on refunds" in rejected.out
    assert api.bodies("POST", "/molt/v1/acceptances/acc_1/reject") == [{"note": "worse on refunds"}]
    header, row = se(["evolve", "accept", "list", "sc_1"], home=tmp_path, api=api).out.splitlines()
    assert cells(row)[cells(header).index("Delta")] == "+0.100"


def test_download_keeps_the_bundle_only_under_the_digest_the_service_sent(tmp_path):
    body = b"\x1f\x8b approved bundle"
    digest = hashlib.sha256(body).hexdigest()
    good = FakeApi({"GET /molt/v1/acceptances/acc_1/bundle": httpx.Response(200, content=body, headers={"x-bundle-sha256": digest})})
    ran = se(["evolve", "accept", "download", "acc_1", "-o", "new.tar.gz", "--json"], home=tmp_path, api=good)
    assert (ran.code, ran.json()["sha256"], (tmp_path / "new.tar.gz").read_bytes()) == (0, digest, body)
    bad = FakeApi({"GET /molt/v1/acceptances/acc_1/bundle": httpx.Response(200, content=b"swapped", headers={"x-bundle-sha256": digest})})
    ran = se(["evolve", "accept", "download", "acc_1", "-o", "other.tar.gz", "--json"], home=tmp_path, api=bad)
    assert (ran.code, ran.error()["code"], ran.error()["expected"]) == (6, "digest_mismatch", digest)
    assert not (tmp_path / "other.tar.gz").exists() and not (tmp_path / "other.tar.gz.part").exists()
    nowhere = FakeApi()
    for out in ("missing-dir/new.tar.gz", "."):
        ran = se(["evolve", "accept", "download", "acc_1", "-o", out, "--json"], home=tmp_path, api=nowhere)
        assert (ran.code, ran.error()["code"]) == (2, "invalid_input")
    assert nowhere.sent == []
    unapproved = FakeApi({"GET /molt/v1/acceptances/acc_1/bundle": error(409, "acceptance_not_approved")})
    assert se(["evolve", "accept", "download", "acc_1", "--json"], home=tmp_path, api=unapproved).error()["code"] == "acceptance_not_approved"


def test_evolve_start_with_effort_and_async_feedback_guidance(tmp_path):
    deep_run = {
        **RUN,
        "id": "run_deep",
        "effort": "deep",
        "budget": {"max_proposals": 30, "max_trials": 300},
    }
    guidance_item = {
        "id": "guid_1",
        "scenario_id": "sc_1",
        "message": "检查返回码并精简提示词",
        "anchor_node_id": "snap_1",
        "scope": "persistent",
        "interrupt": True,
        "state": "queued",
        "applied_run_id": None,
        "applied_node_ids": [],
        "created_at": "2026-12-08T00:00:00Z",
        "applied_at": None,
    }
    api = FakeApi(
        {
            "GET /molt/v1/scenarios/sc_1": SCENARIO,
            "POST /molt/v1/evolve-runs": httpx.Response(201, json={"run": deep_run}),
            "POST /molt/v1/scenarios/sc_1/guidance": httpx.Response(
                201,
                json={"guidance": guidance_item, "interrupted_run_id": "run_deep"},
            ),
            "GET /molt/v1/scenarios/sc_1/guidance": {"guidances": [guidance_item]},
        }
    )
    # Effort is optional; omitting it submits explicit default hyperparameters
    without_effort = se(["evolve", "start", "--scenario", "sc_1", "--json"], home=tmp_path, api=api)
    assert without_effort.code == 0, without_effort.err
    assert api.bodies("POST", "/molt/v1/evolve-runs")[-1] == {
        "scenario_id": "sc_1",
        "budget": {"max_proposals": 10, "max_trials": 100},
    }

    started = se(["evolve", "start", "--scenario", "sc_1", "--effort", "deep"], home=tmp_path, api=api)
    assert started.code == 0, started.err
    assert "deep exploration · proposal limit 30, train trial limit 300" in started.out
    assert api.bodies("POST", "/molt/v1/evolve-runs")[-1] == {"scenario_id": "sc_1", "effort": "deep"}

    # Explicit budget override on top of effort preset
    overridden = se(
        ["evolve", "start", "--scenario", "sc_1", "--effort", "balanced", "--max-trials", "80"],
        home=tmp_path,
        api=api,
    )
    assert overridden.code == 0, overridden.err
    assert api.bodies("POST", "/molt/v1/evolve-runs")[-1] == {
        "scenario_id": "sc_1",
        "effort": "balanced",
        "budget": {"max_proposals": 10, "max_trials": 80},
    }

    fb = se(
        [
            "evolve",
            "feedback",
            "sc_1",
            "检查返回码并精简提示词",
            "--anchor",
            "snap_1",
            "--persistent",
            "--interrupt",
        ],
        home=tmp_path,
        api=api,
    )
    assert fb.code == 0, fb.err
    assert "guid_1 (standing constraint, anchor snap_1); interrupted run run_deep" in fb.out
    assert api.bodies("POST", "/molt/v1/scenarios/sc_1/guidance") == [
        {
            "message": "检查返回码并精简提示词",
            "scope": "persistent",
            "anchor_node_id": "snap_1",
            "interrupt": True,
        }
    ]

    listed = se(["evolve", "comments", "sc_1"], home=tmp_path, api=api)
    assert listed.code == 0, listed.err
    header, row = listed.out.splitlines()
    assert (cells(header), cells(row)) == (["Guidance", "State", "Scope", "Anchor", "Message"], ["guid_1", "waiting to apply", "standing constraint", "snap_1", "检查返回码并精简提示词"])


def test_submit_acceptance_reports_unavailable_directly(tmp_path):
    api = FakeApi({"POST /molt/v1/scenarios/sc_1/acceptances": error(503, "storage_unavailable")})
    ran = se(["evolve", "accept", "submit", "sc_1", "--json"], home=tmp_path, api=api)
    assert ran.code == 5 and ran.error()["code"] == "storage_unavailable"


def test_acceptance_retry_recovers_the_original_receipt_only_in_its_workspace(tmp_path):
    route = "POST /molt/v1/scenarios/sc_1/acceptances"
    api = FakeApi({route: error(503, "storage_unavailable")})
    def submit(workspace):
        return se(["evolve", "accept", "submit", "sc_1", "--workspace", workspace, "--json"], home=tmp_path, api=api)

    assert submit("ws_a").code == 5
    a = api.sent[-1].headers["idempotency-key"]
    assert submit("ws_b").code == 5
    assert api.sent[-1].headers["idempotency-key"] != a
    api.routes[route] = httpx.Response(201, json=acceptance("evaluating"))
    assert submit("ws_a").code == 0
    assert api.sent[-1].headers["x-workspace-id"] == "ws_a"
    assert api.sent[-1].headers["idempotency-key"] == a
    assert submit("ws_a").code == 0
    assert api.sent[-1].headers["idempotency-key"] != a


def test_evolve_with_a_named_harness_does_not_seed_from_an_empty_prompt(tmp_path):
    api = evolve_api([])
    started = se(["evolve", "start", "--benchmark", "bench", "--name", "客服助手",
                  "--agent", "support@v2", "--effort", "fast"], home=tmp_path, api=api)
    assert started.code == 0, started.err
    body, = api.bodies("POST", "/molt/v1/scenarios")
    assert body["harness"] == "support@v2" and "seed_files" not in body
    assert api.sent[-1].headers["idempotency-key"]


def test_a_lost_creation_shows_up_as_the_scenario_and_a_lost_paid_run_resumes_with_its_key(tmp_path):
    api = evolve_api([])
    create_route = "POST /molt/v1/scenarios"
    run_route = "POST /molt/v1/evolve-runs"
    create = ["evolve", "start", "--benchmark", "bench", "--name", SCENARIO["name"], "--agent", "support@v2", "--effort", "fast", "--json"]
    start = ["evolve", "start", "--scenario", SCENARIO["id"], "--effort", "fast", "--json"]

    def launch(command, workspace="ws_test"):
        return se([*command, "--workspace", workspace], home=tmp_path, api=api)

    def keys(route, workspace="ws_test"):
        return {r.headers["idempotency-key"] for r in api.sent
                if f"{r.method} {r.url.path}" == route and r.headers["x-workspace-id"] == workspace}

    # The server has committed the scenario, but even the SDK's internal attempts lose their answers.
    api.routes[create_route] = dropped
    lost = launch(create)
    assert (lost.code, lost.error()["code"], keys(run_route)) == (5, "connection_failed", set())
    # The SDK's attempts within the command send one key, so the scenario is created once.
    created = len(api.bodies("POST", "/molt/v1/scenarios"))
    assert created > 1 and len(keys(create_route)) == 1
    api.routes["GET /molt/v1/scenarios"] = {"scenarios": [SCENARIO]}
    again = launch(create)
    assert (again.code, again.error()["code"], again.error()["scenario_id"]) == (4, "scenario_exists", SCENARIO["id"])
    assert (len(api.bodies("POST", "/molt/v1/scenarios")), keys(run_route)) == (created, set())
    # Starting the paid run loses its answer too: the same command sends the same key, in its workspace only.
    api.routes[run_route] = dropped
    assert launch(start).code == 5
    paid, = keys(run_route)
    assert launch(start, "ws_second").code == 5
    assert paid not in keys(run_route, "ws_second")
    api.routes[run_route] = httpx.Response(201, json={"run": RUN})
    resumed = launch(start)
    assert resumed.code == 0, resumed.err
    assert (resumed.json()["evolve_run"]["id"], keys(run_route)) == (RUN["id"], {paid})
    # Once a start was answered, the next one is another run.
    assert launch(start).code == 0
    assert len(keys(run_route)) == 2
    assert len(api.bodies("POST", "/molt/v1/scenarios")) == created


def test_a_paid_run_lost_after_its_scenario_was_created_resumes_with_its_key_through_the_scenario_command(tmp_path):
    api = evolve_api([])
    api.routes["POST /molt/v1/evolve-runs"] = dropped
    create = ["evolve", "start", "--benchmark", "bench", "--name", SCENARIO["name"], "--agent", "support@v2", "--effort", "fast"]

    def paid_keys():
        return {r.headers["idempotency-key"] for r in api.sent if f"{r.method} {r.url.path}" == "POST /molt/v1/evolve-runs"}

    # The scenario is created; the paid run's answer is lost.
    assert se([*create, "--json"], home=tmp_path, api=api).code == 5
    paid, = paid_keys()
    # Run again, the command finds the scenario and names the command that starts on it, which
    # sends the paid run's key again: the run is started once.
    api.routes["GET /molt/v1/scenarios"] = {"scenarios": [SCENARIO]}
    api.routes["POST /molt/v1/evolve-runs"] = httpx.Response(201, json={"run": RUN})
    again = se([*create, "--json"], home=tmp_path, api=api)
    assert (again.code, again.error()["code"], paid_keys()) == (4, "scenario_exists", {paid})
    _, *argv = shlex.split(_continue_command(build_parser().parse_args(create), again.error()["scenario_id"]))
    resumed = se([*argv, "--json"], home=tmp_path, api=api)
    assert (resumed.code, resumed.json()["evolve_run"]["id"], paid_keys()) == (0, RUN["id"], {paid})
    sent = api.bodies("POST", "/molt/v1/evolve-runs")
    assert all(body == {"scenario_id": SCENARIO["id"], "effort": "fast"} for body in sent)


def test_accept_show_says_whether_the_approved_version_was_saved_to_its_harness(tmp_path):
    for save, said in (({"state": "pending"}, "Agent: being saved"),
                       ({"state": "pending", "code": "eval_unavailable"}, "Agent: being saved (the last try failed for now: eval_unavailable; it is retried automatically)"),
                       ({"state": "saved", "version": 4}, "Agent: saved as version 4"),
                       ({"state": "failed", "code": "harness_driver_required"}, "Agent: not saved (harness_driver_required)")):
        answer = acceptance("approved", 0.7, 0.6, harness_save=save)
        ran = se(["evolve", "accept", "show", "acc_1"], home=tmp_path, api=FakeApi({"GET /molt/v1/acceptances/acc_1": answer}))
        assert ran.code == 0 and said in ran.out, ran.out
    plain = se(["evolve", "accept", "show", "acc_1"], home=tmp_path, api=FakeApi({"GET /molt/v1/acceptances/acc_1": acceptance("approved", 0.7, 0.6)}))
    assert "Agent:" not in plain.out


def test_bridge_is_a_candidate_model_only_and_never_becomes_the_default(tmp_path):
    api = evolve_api([])
    model = "bridge/qwen:8b"
    created = SCENARIO | {"model": model, "allowed_models": [model], "agent": "opencode"}
    api.routes["POST /molt/v1/scenarios"] = httpx.Response(201, json={"scenario": created})
    ran = se(["evolve", "start", "--name", "support", "--benchmark", "bench", "--agent", "support@v3",
              "--effort", "fast", "--model", model, "--json"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    scenario, = api.bodies("POST", "/molt/v1/scenarios")
    run, = api.bodies("POST", "/molt/v1/evolve-runs")
    assert (scenario["agent"], scenario["model"], scenario["harness"]) == ("opencode", model, "support@v3")
    assert run["config"] == {"model": model}


def test_evolve_start_with_wait_follows_the_run_to_its_end_and_status_watch_fails_on_a_failed_run(tmp_path):
    api = evolve_api([SCENARIO])
    api.routes["GET /molt/v1/evolve-runs/run_1"] = [
        {**RUN, "status": "running", "spent": spent(1, 20), "progress": progress(2, 1, "evaluating_train", 24)},
        {**RUN, "status": "completed", "spent": spent(5, 60), "progress": progress(5, 5, "completed", 60)},
    ]
    ran = se(["evolve", "start", "--benchmark", "bench", "--name", "客服助手", "--effort", "fast", "--wait"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    assert "Evolve run run_1  completed" in ran.out
    assert [r.url.path for r in api.sent].count("/molt/v1/evolve-runs/run_1") == 2
    once = evolve_api([SCENARIO])
    assert se(["evolve", "start", "--benchmark", "bench", "--name", "客服助手", "--effort", "fast", "--json"], home=tmp_path, api=once).json()["evolve_run"]["status"] == "pending"
    assert "/molt/v1/evolve-runs/run_1" not in [r.url.path for r in once.sent]
    failed = FakeApi({"GET /molt/v1/evolve-runs/run_1": [{**RUN, "status": "running"}, {**RUN, "status": "failed", "error": "RuntimeError: boom"}]})
    watched = se(["evolve", "status", "run_1", "--watch", "--json"], home=tmp_path, api=failed)
    assert (watched.code, watched.json()["evolve_run"]["status"]) == (1, "failed")
    lost = se(["evolve", "status", "run_1", "--watch", "--json"], home=tmp_path, api=FakeApi({"GET /molt/v1/evolve-runs/run_1": [{**RUN, "status": "running"}, dropped]}))
    assert (lost.code, lost.error()["resume"]) == (5, ["se evolve status run_1 --watch"])


def test_accept_submit_with_wait_returns_when_both_evaluations_end(tmp_path):
    accepted = "acc_" + "1" * 32
    api = FakeApi({"POST /molt/v1/scenarios/sc_1/acceptances": httpx.Response(201, json=acceptance("evaluating")),
                   f"GET /molt/v1/acceptances/{accepted}": [acceptance("evaluating"), acceptance("pending", 0.7, 0.6)]})
    ran = se(["evolve", "accept", "submit", "sc_1", "--wait", "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.json()["acceptance"]["state"]) == (0, "pending"), ran.err
    rejected = FakeApi({"POST /molt/v1/scenarios/sc_1/acceptances": httpx.Response(201, json=acceptance("evaluating")),
                        f"GET /molt/v1/acceptances/{accepted}": acceptance("failed", error="molt: evaluation failed")})
    assert se(["evolve", "accept", "submit", "sc_1", "--wait"], home=tmp_path, api=rejected).code == 1


def test_evolve_start_agent_names_a_saved_agent_and_a_path_is_pointed_at_agent_dir(tmp_path):
    api = evolve_api([])
    (tmp_path / "mine").mkdir()
    ran = se(["evolve", "start", "--benchmark", "bench", "--name", "mine", "--effort", "fast", "--agent", "./mine", "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.error()["code"], api.sent) == (2, "usage", [])
    assert "--agent-dir ./mine" in ran.error()["message"]

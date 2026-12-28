from se_fake import FakeApi, benchmark, benchmark_dir, se

from superevolve.commands.efficiency import score


def test_preview_prefers_same_ids_and_assignment_without_upload(tmp_path):
    source = benchmark_dir(tmp_path / "copy")
    def tasks(split):
        return {"tasks": ["task-1", "task-2"], "items": [
            {"task_id": "task-1", "split": split}, {"task_id": "task-2", "split": "train"}]}
    api = FakeApi({"GET /v1/benchmarks": {"benchmarks": [benchmark("old"), benchmark("live")]},
                   "GET /v1/benchmarks/old/tasks": tasks("test"), "GET /v1/benchmarks/live/tasks": tasks("train")})
    result = se(["benchmark", "push", str(source), "--version", "0.1.0", "--dry-run", "--purpose", "regression", "--json"], home=tmp_path, api=api)
    assert result.code == 0, result.err
    assert result.json()["suggested_name"] == "live"
    assert result.json()["matches"][0]["split_conflicts"] == ["task-1"]
    assert all(req.method == "GET" for req in api.sent)


def test_correctness_gates_efficiency_and_missing_logs_do_not_score():
    row = {"task": "a", "rewards": {"reward": 1}, "started_at": "2026-01-01T00:00:00Z", "finished_at": "2026-01-01T00:00:40Z"}
    call = {"exit": 0, "query": True, "explore": False}
    assert score(row, [call], 20)["score"] == 90
    assert score(row, [call, call], 20)["score"] == 85
    assert score(row, [call, {"exit": 1, "query": False, "explore": True}], 20)["score"] == 80
    assert score(row, [], 20)["score"] is None
    assert score(row, [{}], 20)["score"] is None
    assert score(dict(row, rewards={"reward": 0}), [call], 20)["score"] == 0


def test_regression_does_not_publish_a_copy_under_a_directory_name(tmp_path):
    source = benchmark_dir(tmp_path / "copy")
    api = FakeApi({"GET /v1/benchmarks": {"benchmarks": [benchmark("live")]},
                   "GET /v1/benchmarks/live/tasks": {"tasks": ["task-1", "task-2"]}})
    result = se(["benchmark", "push", str(source), "--version", "0.1.0", "--purpose", "regression"], home=tmp_path, api=api)
    assert result.code != 0 and "--name" in result.err
    assert all(req.method == "GET" for req in api.sent)


def test_missing_capability_and_ungraded_task_remain_visible():
    from superevolve.commands.coverage import coverage
    result = coverage([{"task_id": "a"}, {"task_id": "b"}], {"a", "b"}, {"a"},
                      {"access": ["a", "a", "c"], "rollback": []})
    assert result["ungraded"] == ["b"] and result["unmapped"] == ["b"]
    assert result["dimensions"]["access"]["missing"] == ["c"]
    assert result["dimensions"]["rollback"]["expected"] == 0


def test_preview_and_init_are_required_steps_not_exploration():
    row = {"task": "a", "rewards": {"reward": 1}, "started_at": "2026-01-01T00:00:00Z", "finished_at": "2026-01-01T00:00:10Z"}
    calls = [{"exit": 0, "explore": True, "query": False, "args": s.split()} for s in
             ["--version", "benchmark author start --dry-run", "benchmark init sample"]]
    assert score(row, calls, 20, "preview-init")["explorations"] == 1
    assert score(row, calls[1:], 20, "preview-init")["score"] == 100
    assert score(row, calls[:2], 20, "preview-init")["score"] == 0


def test_status_pins_the_actual_run_and_workspace(tmp_path):
    from se_fake import API, KEY, eval_run
    api = FakeApi({"GET /v1/eval-runs/evr_1": eval_run(session_id="ses_9")})
    result = se(["eval", "status", "evr_1", "--json"], home=tmp_path, api=api,
                env={"SE_API": API, "SE_KEY": KEY, "SE_CONSOLE": "https://console.test"})
    assert result.json()["console_url"] == "https://console.test/console/flame/ses_9?panel=eval&run=evr_1&workspace_id=ws_test"


def test_codex_links_to_site_details_instead_of_chat(tmp_path):
    from se_fake import API, KEY, eval_run
    from test_se_evolve_accept import RUN
    api = FakeApi({"GET /v1/eval-runs/evr_1": eval_run(session_id="ses_9"), "GET /molt/v1/evolve-runs/run_1": RUN})
    env = {"SE_API": API, "SE_KEY": KEY, "SE_CONSOLE": "https://console.test", "SE_CLIENT": "codex", "SE_WORKSPACE_ID": "ws_test"}
    for kind, rid, path in [("eval", "evr_1", "evaluations/evr_1?view=panel&"), ("evolve", "run_1", "evolve/sc_1?run=run_1&")]:
        data = se([kind, "status", rid, "--json"], home=tmp_path, api=api, env=env).json()
        assert data["console_url"] == "https://console.test/console/" + path + "workspace_id=ws_test"
        assert data["open_in"] == "codex_browser"


def test_list_prefers_localized_task_title_without_losing_reference(monkeypatch):
    from superevolve.commands import catalog
    sample = {"name": "support-id", "version": 2, "display_metadata": {"title": "Can support issue refunds?", "title_zh": "客服能正确退款吗？"}}
    for lang, title in (("zh", "客服能正确退款吗？"), ("en", "Can support issue refunds?")):
        monkeypatch.setattr(catalog, "spoken", lambda lang=lang: lang)
        assert catalog.bench_table([sample]).rows[0][0] == title + " (support-id)"
        assert catalog.bench_table([{**sample, "display_metadata": None}]).rows[0][0] == "support-id"
        assert catalog.bench_table([{**sample, "version": 2, "version_tag": "0.2.0"}]).rows[0][1] == "0.2.0"


def test_combined_preview_is_one_successful_call():
    row = {"task": "x", "rewards": {"reward": 1}, "started_at": "2026-01-01T00:00:00Z", "finished_at": "2026-01-01T00:00:10Z"}
    call = {"args": ["benchmark", "author", "start", "--dry-run", "--sample-dir", "demo"], "exit": 0, "query": False, "explore": False}
    assert score(row, [call], 20, "preview-init")["score"] == 100
    assert score(row, [call, call], 20, "preview-init")["repeats"] == 2
    assert score(row, [{**call, "exit": 1}], 20, "preview-init")["score"] == 0


def test_list_separates_same_title_by_tags_and_keeps_identifiers():
    from superevolve.commands import catalog
    table = catalog.bench_table([
        {"name": name, "display_metadata": {"title": "Returns", "tags": [tag]}, "description": "Check refund"}
        for name, tag in (("ret-a", "baseline"), ("ret-b", "holdout"))
    ])
    assert [row[0] for row in table.rows] == ["Returns (ret-a) [baseline]", "Returns (ret-b) [holdout]"]
    assert all(row[-1] == "Check refund" for row in table.rows)

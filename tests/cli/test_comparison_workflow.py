import io
import json

import pytest

from superevolve import cli, panel
from superevolve.comparison import identity, read, save, snapshot, versions
from superevolve.comparison_record import change
from superevolve.comparison_tasks import link_task
from superevolve.comparison_workflow import save_workflow, workflow
from superevolve.errors import CliError


def fixture(root):
    page, _ = snapshot({"rows": [{"original": "input", "before": "left", "after": "right"}]})
    save(root, page)
    link_task(root, page, "one", "One")
    key = identity(page)
    plan = {"source": key, "roles": ["answer", "current"], "choice": "overall", "preferences": [
        {"title": "A", "id": "a", "criterion": "check quality", "reason": "purpose", "state": "draft", "rows": [1]}],
        "benchmark": "bench", "questions": [
            {"id": "q", "title": "Q", "mode": "scored", "split": "train", "preferences": ["a"],
             "delivery": "output", "expectation": "intent", "criteria": "checks", "instruction": "task"}],
        "results": [{"title": "R", "id": "r", "view": key, "kind": "replay",
                     "questions": ["q"], "scores": [.4], "previous": [.8], "note": "archived"}]}
    return page, plan


def test_evidence_reopens_without_touching_runs(tmp_path):
    page, plan = fixture(tmp_path)
    history = versions(tmp_path)
    assert workflow(tmp_path, "one", history)["revisions"] == []
    save_workflow(tmp_path, "one", plan, history)
    first = workflow(tmp_path, "one", history)
    save_workflow(tmp_path, "one", plan, history)
    assert len(workflow(tmp_path, "one", history)["revisions"]) == 1
    save_workflow(tmp_path, "one", {**plan, "choice": "new feedback"}, history)
    assert workflow(tmp_path, "one", history)["choice"] == "new feedback"
    assert workflow(tmp_path, "one", history, first["revision"])["choice"] == "overall"
    assert versions(tmp_path) == history
    assert read(tmp_path, identity(page)) == page
    with pytest.raises(CliError):
        save_workflow(tmp_path, "another", plan, history)


@pytest.mark.parametrize("field,change", [
    ("preferences", {"rows": [0]}), ("preferences", {"state": "confirmed"}),
    ("questions", {"preferences": ["unknown"]}), ("questions", {"mode": "arena"}),
    ("results", {"scores": []}), ("results", {"previous": ["invalid"]}),
    ("results", {"kind": "acceptance"}), ("results", {"view": "missing"}), ("results", {"side": 2}),
])
def test_broken_references_and_invented_confirmations_rejected(tmp_path, field, change):
    _, plan = fixture(tmp_path)
    plan[field][0].update(change)
    with pytest.raises(CliError):
        save_workflow(tmp_path, "one", plan, versions(tmp_path))


def test_acceptance_requires_held_out_evidence_and_a_decision(tmp_path):
    _, plan = fixture(tmp_path)
    views = versions(tmp_path)
    plan["candidates"] = [{"id": "c", "title": "candidate", "change": "rule", "artifact": "file", "result": "r"}]
    with pytest.raises(CliError):
        save_workflow(tmp_path, "one", plan, views)
    run = plan["results"][0]
    run.pop("previous")
    run["kind"] = "run"
    plan["results"].append({**run, "id": "other", "kind": "acceptance", "questions": ["h"]})
    plan["questions"].append({**plan["questions"][0], "id": "h", "split": "holdout"})
    plan["acceptance"] = [{"id": "a", "title": "decision", "result": "other", "candidate": "c",
                           "note": "record", "decision": "adopted"}]
    with pytest.raises(CliError):
        save_workflow(tmp_path, "one", plan, views)
    plan["acceptance"][0]["confirmation"] = "approved"
    save_workflow(tmp_path, "one", plan, views)


def test_command_keeps_existing_source_and_reports_distinct_counts(tmp_path, monkeypatch):
    from superevolve.comparison import directory
    page, plan = fixture(directory(tmp_path))
    (tmp_path / "plan.json").write_text(json.dumps(plan))
    pages = []
    monkeypatch.setattr(panel, "comparison_link", lambda home, page, environ, **kw: pages.append(page) or "http://127.0.0.1:1234/console/panel.html")
    for extra in (["plan.json"], []):
        out = io.StringIO()
        assert cli.main(["eval", "table", *extra, "--task", "one", "--json"], home=tmp_path,
                        cwd=tmp_path, environ={"LC_ALL": "en"}, stdout=out) == 0
        value = json.loads(out.getvalue())
        assert value["view_id"] == identity(page) and pages[-1] == page
        assert value["candidates"] == value["acceptance"] == 0
        assert value["preferences"] == value["questions"] == value["results"] == 1
        assert "overall" not in out.getvalue()


def test_a_run_keeps_what_made_it(tmp_path):
    _, plan = fixture(tmp_path)
    result, make = plan["results"][0], {"prompt": "Default", "model": "Flash", "harness": "Claude Code"}
    good = {**plan, "roles": ["answer", "current"], "results": [{**result, "side": 1, "make": make}]}
    save_workflow(tmp_path, "one", good, versions(tmp_path))
    saved = workflow(tmp_path, "one", versions(tmp_path))
    assert saved["roles"] == good["roles"] and saved["results"][0]["make"] == make
    bare = {k: v for k, v in result.items() if k != "side"}
    bad = [{**good, "roles": roles} for roles in (["answer"], ["answer", "poem"], [["answer"], "current"])]
    bad += [{**good, "results": [{**result, "side": 1, "make": one}]} for one in ({}, {"version": "1"}, {"model": " "}, "Flash")]
    bad.append({**good, "results": [{**bare, "make": make}]})
    for value in bad:
        with pytest.raises(CliError):
            save_workflow(tmp_path, "one", value, versions(tmp_path))


def test_titles_name_one_thing(tmp_path):
    _, plan = fixture(tmp_path)
    with pytest.raises(CliError):
        save_workflow(tmp_path, "one", {**plan, "columns": ["Preferred", "Flame · default"]}, versions(tmp_path))
    rows = [{"original": "input", "before": "left", "after": "right"}]
    for value in ({"title": "Naming · right?", "rows": rows}, {"columns": ["Task", "Old", "Flame · default"], "rows": rows}):
        (tmp_path / "pair.json").write_text(json.dumps(value))
        assert cli.main(["eval", "table", "pair.json", "--json"], home=tmp_path, cwd=tmp_path, environ={"LC_ALL": "en"},
                        stdout=io.StringIO(), stderr=io.StringIO()) != 0


def test_a_row_is_one_question(tmp_path):
    page, _count = snapshot({"rows": [{"original": n, "before": "left", "after": "right"} for n in ("a", "b")]})
    save(tmp_path, page)
    link_task(tmp_path, page, "two", "Two")
    history, base = versions(tmp_path), fixture(tmp_path / "other")[1]
    whole = base["questions"][0]

    def plan(*questions, **more):
        return {"source": identity(page), "roles": ["answer", "current"], "preferences": base["preferences"], "benchmark": "bench",
                "questions": [{**whole, "id": f"q{i}", **q} for i, q in enumerate(questions)], "tasks": ["a", "b"], **more}

    alone = plan({"rows": [1], "instruction": "name\n\na"}, {"rows": [2], "instruction": "name\n\nb"}, originals=[["name", "a"], ["name", "b"]])
    save_workflow(tmp_path, "two", alone, history)
    batch = plan({"rows": [1, 2], "instruction": "name\n\na\n\nb"}, originals=[["name", "a"], ["name", "b"]])
    for wrong in (batch, plan({"rows": [1]}, {"rows": [1]}), {**alone, "originals": [["name"], ["name", "b"]]}):
        with pytest.raises(CliError):
            save_workflow(tmp_path, "two", wrong, history)
    # A table saved before the rule still opens.
    old = json.dumps(batch, sort_keys=True)
    change(tmp_path, "two", lambda found: found["plans"].append({"id": identity(old), "saved": 1, "plan": batch}))
    assert workflow(tmp_path, "two", history, identity(old))["questions"][0]["rows"] == [1, 2]


def test_every_row_has_its_task(tmp_path):
    _page, plan = fixture(tmp_path)
    history = versions(tmp_path)
    save_workflow(tmp_path, "one", {**plan, "tasks": ["name this set"]}, history)
    assert workflow(tmp_path, "one", history)["tasks"] == ["name this set"]
    for wrong in ([], ["a", "b"], [" "], "name", [1]):
        with pytest.raises(CliError):
            save_workflow(tmp_path, "one", {**plan, "tasks": wrong}, history)
    save_workflow(tmp_path, "one", {**plan, "tasks": ["set a"], "types": ["naming"]}, history)
    assert workflow(tmp_path, "one", history)["types"] == ["naming"]
    for wrong in ([], ["a", "b"], [" "], "naming", ["a · b"]):
        with pytest.raises(CliError):
            save_workflow(tmp_path, "one", {**plan, "tasks": ["set a"], "types": wrong}, history)
    save_workflow(tmp_path, "one", {**plan, "tasks": ["set a"], "answers": ["expected"]}, history)
    assert workflow(tmp_path, "one", history)["answers"] == ["expected"]
    for wrong in ("expected", [], ["good"], ["expected", "standard"], [["expected"]]):
        with pytest.raises(CliError):
            save_workflow(tmp_path, "one", {**plan, "tasks": ["set a"], "answers": wrong}, history)
    asked = {**plan, "tasks": ["name this set"], "originals": [["task"]]}
    save_workflow(tmp_path, "one", asked, history)
    assert workflow(tmp_path, "one", history)["originals"] == [["task"]]
    for wrong in ([["rewritten"]], [[]], [], ["task"]):
        with pytest.raises(CliError):
            save_workflow(tmp_path, "one", {**asked, "originals": wrong}, history)
    aimed = {**plan, "goal": "names people understand"}
    save_workflow(tmp_path, "one", aimed, history)
    assert workflow(tmp_path, "one", history)["goal"] == "names people understand"
    for wrong in ("", " ", 1, "one · two"):
        with pytest.raises(CliError):
            save_workflow(tmp_path, "one", {**plan, "goal": wrong}, history)


def test_a_run_names_what_was_added_to_the_agent(tmp_path):
    _page, plan = fixture(tmp_path)
    history = versions(tmp_path)
    run = {"id": "made", "title": "default", "kind": "business", "view": plan["source"], "note": "run", "side": 0, "make": {"prompt": "pack"}}
    others = plan.get("results", [])
    (tmp_path / "artifacts").mkdir(exist_ok=True)
    (tmp_path / "artifacts" / (plan["source"] + ".json")).write_text(json.dumps([{"name": "rules", "content": "one"}]))
    for pack in ([], ["rules"]):
        save_workflow(tmp_path, "one", {**plan, "results": [*others, {**run, "pack": pack}]}, history)
        assert workflow(tmp_path, "one", history)["results"][-1]["pack"] == pack
    for wrong in ({"pack": "rules"}, {"pack": [""]}, {"pack": ["rules", "rules"]}, {"pack": ["missing"]}, {"pack": ["rules"], "make": {"model": "m"}}):
        with pytest.raises(CliError):
            save_workflow(tmp_path, "one", {**plan, "results": [*others, {**run, **wrong}]}, history)


def test_a_question_needs_no_preference(tmp_path):
    _page, plan = fixture(tmp_path)
    history = versions(tmp_path)
    questions = [{**q, "preferences": []} for q in plan["questions"]]
    save_workflow(tmp_path, "one", {**plan, "preferences": [], "questions": questions}, history)
    assert workflow(tmp_path, "one", history)["questions"][0]["preferences"] == []
    for wrong in (None, "p", ["missing"]):
        with pytest.raises(CliError):
            save_workflow(tmp_path, "one", {**plan, "questions": [{**q, "preferences": wrong} for q in plan["questions"]]}, history)


def test_a_table_starts_from_standard_answers(tmp_path):
    _page, plan = fixture(tmp_path)
    history = versions(tmp_path)
    before = {k: v for k, v in plan.items() if k != "roles"}
    for wrong in (before, {**plan, "roles": ["current", "current"]}, {**plan, "roles": ["current", "answer"]}):
        with pytest.raises(CliError, match="standard or expected answers"):
            save_workflow(tmp_path, "one", wrong, history)
    # Saved before this rule: it still opens.
    change(tmp_path, "one", lambda found: found.setdefault("plans", []).append({"id": identity(json.dumps(before)), "saved": 1, "plan": before}))
    assert "roles" not in workflow(tmp_path, "one", history)

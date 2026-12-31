import hashlib
import json
import subprocess
import sys
from pathlib import Path

from superevolve.comparison import (
    identity,
    read,
    save,
    snapshot,
    versions,
    with_artifacts,
)
from superevolve.comparison_check import settle
from superevolve.comparison_record import record
from superevolve.comparison_tasks import link_task
from superevolve.comparison_workflow import workflow


def before(root):
    """An archive as it was kept before: names, criteria and answers each in a file, runs under a digest, plans in their own folder."""
    rows = [{"original": f"task {case}", "before": "—", "after": "right"} for case in ("one", "two")]
    page, _ = snapshot({"title": "Plots", "rows": rows, "case_ids": ["one", "two"], "runs": [{"id": "A"}, {"id": "B"}]})
    save(root, page, task="plots")
    link_task(root, page, "plots", "Plots")
    view, about = identity(page), root / "outputs" / "about"
    about.mkdir(parents=True)
    (root / "outputs" / "runs").mkdir()
    plan = {"source": view, "roles": ["answer", "current"], "tasks": ["first", "second"]}
    for what, value in {"runs": {"A": {"name": "Flash", "about": "driver", "make": {"model": "Flash"}}}, "cases": {"one": {"task": "Draw it", "type": "chart"}},
                        "criteria": {"one": ["it is drawn"]}, "standard": {"two": {"files": [], "reply": "42"}}, "because": {"*": {"check": "said"}, "one": {"check": "so"}}}.items():
        (about / f"plots.{what}.json").write_text(json.dumps(value))
    run = hashlib.sha256(json.dumps(["plots", "A"]).encode()).hexdigest()
    (root / "outputs" / "runs" / (run + ".json")).write_text(json.dumps({"one": {"files": [], "reply": "said", "score": 80}}))
    (root / "outputs" / (view + ".json")).write_text(json.dumps({"1.after": {"files": [], "note": "by cell"}}))
    old = json.dumps(plan)
    (root / "workflows" / "plots").mkdir(parents=True)
    (root / "workflows" / "plots" / (identity(old) + ".json")).write_text(old)
    return view, plan, identity(old)


def test_an_archive_from_before_becomes_one_record_and_shows_the_same(tmp_path):
    root = tmp_path / "store"
    view, plan, key = before(root)
    kept = {path: path.read_bytes() for folder in ("outputs", "workflows") for path in (root / folder).rglob("*.json")}
    page = json.loads(with_artifacts(root, read(root, view)))
    assert page["columns"][1] == "Flash" and page["makes"] == [{"model": "Flash"}, None]
    first, second = page["rows"]
    assert (first["task"], first["type"], first["criteria"]) == ("Draw it", "chart", ["it is drawn"])
    assert first["before_output"]["score"] == 80 and second["standard_output"]["reply"] == "42"
    assert workflow(root, "plots", versions(root))["revision"] == key
    assert workflow(root, "plots", versions(root))["tasks"] == plan["tasks"]
    found = record(root, "plots")
    assert found["because"] == {"check": "said"} and found["questions"]["one"]["because"] == {"check": "so"}
    assert found["cells"] == {view: {"1.after": {"files": [], "note": "by cell"}}}
    assert settle(root, view)["must_fix"]["make"]["first"] == ["A", "B"]
    assert [path.name for path in (root / "tables").iterdir()] == ["plots.json"] and not list(root.glob(".tables-*"))
    assert all(path.read_bytes() == data for path, data in kept.items())


def test_an_archive_is_converted_once(tmp_path):
    root = tmp_path / "store"
    before(root)
    record(root, "plots")
    (root / "outputs" / "about" / "plots.criteria.json").write_text(json.dumps({"one": ["something else"]}))
    assert record(root, "plots")["questions"]["one"]["criteria"] == ["it is drawn"]


def test_two_programs_changing_a_table_lose_nothing(tmp_path):
    code = ("import sys; from pathlib import Path; from superevolve.comparison_record import change\n"
            "for n in range(40): change(Path(sys.argv[1]), 'one', lambda found: found.setdefault('questions', {}).update({sys.argv[2] + str(n): {}}))")
    going = [subprocess.Popen([sys.executable, "-c", code, str(tmp_path), name], env={"PYTHONPATH": str(Path(__file__).parents[2] / "src")}) for name in "abc"]
    assert [one.wait() for one in going] == [0, 0, 0]
    assert len(record(tmp_path, "one")["questions"]) == 120

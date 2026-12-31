"""An agent reads the questions of a saved table alone and hands in its own answers as a column (comparison_answered.py)."""
import io
import json

import httpx
import pytest
from table_service import Workspace

from superevolve import cli
from superevolve.comparison import (
    BLANK,
    directory,
    identity,
    read,
    save,
    snapshot,
    versions,
)
from superevolve.comparison_store import bring_together
from superevolve.comparison_tasks import link_task

RUN = {"id": "codex-1", "prompt": "no skills", "model": "GPT", "harness": "Codex"}


@pytest.fixture
def run(tmp_path):
    root = directory(tmp_path)
    page, _ = snapshot({"title": "Names", "columns": ["Task", "Expected", "First"], "case_ids": ["a", "b"], "runs": [{"id": "mine"}, {"id": "first"}],
                        "rows": [{"original": "ask " + n, "before": "right " + n, "after": "tried " + n} for n in "ab"]})
    save(root, page, task="naming")
    link_task(root, page, "naming", "Names")

    def go(*more, answers=None):
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(["eval", "table", *more, "--json"], home=tmp_path, cwd=tmp_path, environ={"LC_ALL": "en", "SE_TELEMETRY": "0"},
                        stdin=io.StringIO(json.dumps(answers)), stdout=out, stderr=err)
        return json.loads(out.getvalue()) if code == 0 else json.loads(err.getvalue())["error"]["message"]
    go.root = root
    return go


def test_the_questions_come_without_an_answer(run):
    found = run("naming", "--questions")
    assert found == {"task_id": "naming", "questions": [{"case": "a", "task": "ask a"}, {"case": "b", "task": "ask b"}]}
    assert "saved table only" in run("naming", "--questions", "--title", "x")


def test_an_agents_answers_are_a_column_beside_the_expected_ones(run, tmp_path):
    (tmp_path / "plot.csv").write_text("x")
    done = run("-", "--task", "naming", answers={"run": RUN, "answers": [{"case": "b", "reply": "mine b", "description": "why", "files": ["plot.csv"]}]})
    page = json.loads(read(run.root, done["view_id"]))
    assert [(row["before"], row["after"]) for row in page["rows"]] == [("right a", BLANK), ("right b", "mine b")]
    assert page["columns"] == ["Task", "Expected", "GPT"] and page["runs"] == [{"id": "mine"}, {"id": "codex-1"}] and page["rows"][1]["after_meta"]["description"] == "why"
    assert len(versions(run.root)) == 2  # The one before is still there.
    service, other = Workspace(), directory(tmp_path / "other")
    place = {"eval": "https://eval.test", "key": "secret", "workspace": ""}
    for root in (run.root, other):
        assert bring_together(root, "naming", place, httpx.MockTransport(service))
    assert identity(read(other, done["view_id"])) == done["view_id"]


@pytest.mark.parametrize(("answers", "said"), [
    ({"run": {**RUN, "model": ""}, "answers": [{"case": "a", "reply": "x"}]}, "run with its id"),
    ({"run": RUN, "answers": []}, "non-empty list"),
    ({"run": RUN, "answers": [{"case": "c", "reply": "x"}]}, "case of a question"),
    ({"run": RUN, "answers": [{"case": "a", "reply": " "}]}, "case of a question"),
    ({"run": RUN, "answers": [{"case": "a", "reply": "x"}, {"case": "a", "reply": "y"}]}, "answered twice"),
    ({"run": {**RUN, "id": "mine"}, "answers": [{"case": "a", "reply": "x"}]}, "distinct run IDs"),
])
def test_what_does_not_fit_the_table_is_refused(run, answers, said):
    assert said in run("-", "--task", "naming", answers=answers) and len(versions(run.root)) == 1


def test_answers_are_kept_where_no_page_can_be_served(run, monkeypatch):
    run("-", "--task", "naming", answers={"runs": [{"id": "mine", "name": "Mine", "about": "By hand", "make": {"prompt": "none", "model": "none", "harness": "a person"}}]})
    monkeypatch.setattr("superevolve.panel.comparison_link", lambda *_a, **_kw: None)
    done = run("-", "--task", "naming", answers={"run": RUN, "answers": [{"case": "a", "reply": "x"}]})
    assert done["page"] == "unavailable" and read(run.root, done["view_id"])

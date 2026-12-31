"""se compare --runs fills a table with what the platform keeps of a run: no more, and nothing of its own."""

import io
import json
import tarfile
from pathlib import Path

import httpx
import pytest
from se_fake import FakeApi, error, eval_run, se, trial

from superevolve import panel
from superevolve.commands.table_runs import model_name
from superevolve.comparison import read, with_artifacts
from superevolve.comparison_evals import delivered, judged, points, said
from superevolve.comparison_ratings import rate

PYTEST = """=================================== FAILURES ===================================
___________________________ TestOut.test_content ___________________________

E           AssertionError: PO number mismatch on page 4
E           assert 1 == 2
=========================== short test summary info ============================
PASSED ../tests/test_out.py::TestOut::test_exists
FAILED ../tests/test_out.py::TestOut::test_content - AssertionError: PO...
"""
TESTS = 'class TestOut:\n    def test_exists(self):\n        """The report is there."""\n    def test_content(self):\n        """The report is right."""\n'


def package(tasks):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as archive:
        for name, text in tasks.items():
            info = tarfile.TarInfo(name)
            info.size = len(text.encode())
            archive.addfile(info, io.BytesIO(text.encode()))
    return out.getvalue()


TASKS = {
    "invoice/task.toml": '[metadata]\ntitle = "Invoices"\ncategory = "Office"\n', "invoice/instruction.md": "# Find fraud\n\nWrite report.json",
    "invoice/tests/test.sh": "pytest /tests/test_out.py -rA\n", "invoice/tests/test_out.py": TESTS,
    "invoice/solution/solve.sh": "cat > /app/report.json <<'END'\n{\"fraud\": 1}\nEND\n",
    "sum/task.toml": "", "sum/instruction.md": "Add the numbers", "sum/tests/test.sh": "check /app/answer.txt\n",
}


def trail(reply):
    return json.dumps({"steps": [{"source": "user", "message": "asked"}, {"source": "agent", "message": reply}]})


class Platform(FakeApi):
    """Two runs of two tasks, and the run of the reference solutions."""

    def __init__(self, **changes):
        super().__init__()
        self.runs = {"evr_a": eval_run("evr_a", state="finished", settled=True, finished=2, run_type="agent", model="m-1"),
                     "evr_b": eval_run("evr_b", state="finished", settled=True, finished=2, run_type="agent", model="m-2"),
                     "evr_o": eval_run("evr_o", state="finished", settled=True, finished=1, run_type="oracle")}
        self.trials = {"evr_a": [trial("invoice", 0), trial("sum", 1)], "evr_b": [trial("invoice", 1), trial("sum", None, error_type="AgentTimeoutError")], "evr_o": [trial("sum", 1)]}
        self.files = {("evr_a", "invoice"): {"agent/trajectory.json": trail("Report written"), "verifier/test-stdout.txt": PYTEST, "artifacts/logs/artifacts/report.json": '{"fraud": 2}',
                                             "artifacts/manifest.json": "[]"},
                      ("evr_a", "sum"): {"agent/trajectory.json": trail("42")}, ("evr_o", "sum"): {"artifacts/app/answer.txt": "42"},
                      ("evr_b", "invoice"): {"agent/trajectory.json": trail("Done"), "verifier/test-stdout.txt": PYTEST.replace("FAILED", "PASSED").replace(" - AssertionError: PO...", "")}}
        self.package = package(TASKS)
        for name, value in changes.items():
            setattr(self, name, value)

    def handle(self, request):
        parts = request.url.path.strip("/").split("/")
        if parts[:2] == ["v1", "eval-runs"] and len(parts) == 2:
            return httpx.Response(200, json={"eval_runs": list(self.runs.values())})
        if parts[:2] == ["v1", "eval-runs"]:
            run = parts[2]
            if len(parts) == 3:
                return httpx.Response(200, json=self.runs[run])
            if len(parts) == 4:
                return httpx.Response(200, json={"trials": self.trials[run]})
            files = self.files.get((run, parts[4].removeprefix("tr_")), {})
            if len(parts) == 6:
                return httpx.Response(200, json={"files": [{"path": path, "size": len(text), "sha256": "0" * 64} for path, text in files.items()]})
            return httpx.Response(200, content=files["/".join(parts[6:])].encode())
        if parts[:2] == ["v1", "datasets"] and self.package:
            return httpx.Response(200, content=self.package, headers={"x-dataset-version": "1", "content-type": "application/gzip"})
        return error(404, "not_found")


@pytest.fixture
def opened(monkeypatch):
    pages = []
    monkeypatch.setattr(panel, "comparison_link", lambda home, page, environ, **more: pages.append(page) or "http://127.0.0.1:1/")
    return pages


def rows_of(home, ran):
    root = home / ".config" / "superevolve" / "comparisons"
    return {row["case"]: row for row in (dict(row, case=case) for case, row in zip(["invoice", "sum"], json.loads(with_artifacts(root, read(root, ran.json()["view_id"])))["rows"], strict=True))}


def test_two_runs_fill_the_whole_table(tmp_path, opened):
    ran = se(["--json", "eval", "table", "evr_a", "evr_b"], home=tmp_path, api=Platform())
    assert ran.code == 0, ran.err
    assert ran.json()["task_id"] == "bench-v1" and len(opened) == 1
    assert ran.json()["ready"] is True and {what: one["first"] for what, one in ran.json()["optional"].items()} == {"criteria": ["sum"], "score": ["sum.after"], "scores": ["sum.before"]}
    assert json.loads(read(tmp_path / ".config" / "superevolve" / "comparisons", ran.json()["view_id"]))["columns"][1:] == ["M 1", "M 2"]
    rows = rows_of(tmp_path, ran)
    invoice, total = rows["invoice"], rows["sum"]
    assert (invoice["original"], invoice["type"], invoice["task"]) == ("Invoices", "Office", "# Find fraud\n\nWrite report.json")
    assert invoice["criteria"] == ["The report is there.", "The report is right."]
    before, after = invoice["before_output"], invoice["after_output"]
    assert [file["name"] for file in before["files"]] == ["report.json"] and before["score"] == 0
    assert before["scores"][1] == {"score": 0, "reason": "AssertionError: PO number mismatch on page 4"}
    assert "files" not in after and after["reply"] == "Done" and [one["score"] for one in after["scores"]] == [100, 100]
    assert [file["head"] for file in invoice["standard_output"]["files"]] == ['{"fraud": 1}\n']  # What solve.sh writes out.
    assert total["standard_output"] == {"files": [], "reply": "42"}  # What its run left: one text is shown as its words.
    assert "criteria" not in total and total["before_output"]["score"] == 100  # A script is no criterion to a reader.
    unread = ran.json()["to_read"]
    assert list(unread) == ["sum"] and unread["sum"]["lacks"] == ["criteria", "scores.before"]  # Nothing is asked of a side that has no score.
    folder = Path(unread["sum"]["folder"])
    assert (folder / "tests/test.sh").read_text() == "check /app/answer.txt\n" and (folder / "before/agent/trajectory.json").is_file()
    assert "score" not in total["after_output"]  # It timed out: there is no score to make up.
    assert ran.json()["files"]["without"] == {"criteria": {"count": 1, "first": ["sum"]}, "score": {"count": 1, "first": ["sum.after"]}, "item_scores": {"count": 1, "first": ["sum.before"]}}


def test_criteria_and_answers_written_over_stay_when_the_run_is_read_again(tmp_path, opened):
    first = se(["--json", "eval", "table", "evr_a"], home=tmp_path, api=Platform())
    assert first.code == 0, first.err
    assert first.json()["files"]["not_run"] == 2  # The other side is for the next run.
    (tmp_path / "mine.json").write_text(json.dumps({"rows": [{"case": "sum", "criteria": ["The sum is 42"], "standard": {"reply": "forty-two"},
                                                         "before": {"score": 100, "scores": [{"score": 100, "reason": "42"}]}}]}))
    assert se(["--json", "eval", "table", "mine.json", "--task", "bench-v1"], home=tmp_path, api=Platform()).code == 0
    again = se(["--json", "eval", "table", "evr_a", "evr_b"], home=tmp_path, api=Platform())
    assert again.code == 0, again.err
    rows = rows_of(tmp_path, again)
    assert "to_read" not in again.json() and rows["sum"]["before_output"]["scores"] == [{"score": 100, "reason": "42"}]  # Nothing is asked twice.
    assert rows["sum"]["criteria"] == ["The sum is 42"] and rows["sum"]["standard_output"]["reply"] == "forty-two"
    assert len(rows["invoice"]["criteria"]) == 2 and len(rows["invoice"]["before_output"]["scores"]) == 2


def test_a_benchmark_whose_tasks_are_not_given_out_still_shows_its_runs(tmp_path, opened):
    ran = se(["--json", "eval", "table", "evr_a", "evr_b"], home=tmp_path, api=Platform(package=None))
    assert ran.code == 0, ran.err
    rows = rows_of(tmp_path, ran)
    assert ran.json()["tasks_read"] is False and rows["invoice"]["task"] == "asked"
    assert rows["invoice"]["criteria"] == ["TestOut::test_exists", "TestOut::test_content"] and "criteria" not in rows["sum"]


@pytest.mark.parametrize("change,code", [({"holdout": True}, "held_out"), ({"version": 2}, "invalid_input")])
def test_runs_that_make_no_table_are_refused(tmp_path, opened, change, code):
    api = Platform()
    api.runs["evr_b"] = {**api.runs["evr_b"], **change}
    ran = se(["--json", "eval", "table", "evr_a", "evr_b"], home=tmp_path, api=api)
    assert ran.code != 0 and ran.error()["code"] == code and not opened


def test_a_table_is_the_same_one_from_the_first_trial_to_the_last(tmp_path, opened):
    api = Platform()
    ended, api.trials["evr_a"] = api.trials["evr_a"], [{**api.trials["evr_a"][0], "finished_at": "2026-01-01T00:00:00Z"}]
    done, api.runs["evr_a"] = api.runs["evr_a"], {**api.runs["evr_a"], "settled": False, "state": "running", "task_ids": ["invoice", "sum"]}
    early = se(["--json", "eval", "table", "evr_a"], home=tmp_path, api=api)
    assert early.code == 0, early.err
    rows = rows_of(tmp_path, early)
    assert early.json()["running"] is True and rows["invoice"]["before_output"]["score"] == 0
    assert rows["sum"]["before_output"] == {"files": [], "reply": ""} and rows["sum"]["task"] == "Add the numbers"  # Its turn has yet to come.
    api.trials["evr_a"], api.runs["evr_a"] = ended, done
    late = se(["--json", "eval", "table", "evr_a"], home=tmp_path, api=api)
    assert late.code == 0, late.err
    assert late.json()["view_id"] == early.json()["view_id"] and "running" not in late.json()
    assert rows_of(tmp_path, late)["sum"]["before_output"]["score"] == 100


def test_cells_with_files_alone_are_rated_apart(tmp_path, opened):
    api = Platform()
    for run, left in (("evr_a", "1"), ("evr_b", "2")):
        api.files[run, "sum"] = {"artifacts/app/answer.txt": left}
    ran = se(["--json", "eval", "table", "evr_a", "evr_b"], home=tmp_path, api=api)
    root = tmp_path / ".config" / "superevolve" / "comparisons"
    assert rate(root, ran.json()["view_id"], 2, "before", "good") == {"2.before": "good"}


def test_a_column_says_what_produced_it(tmp_path, opened):
    api = Platform()
    api.runs["evr_a"] |= {"model": "deepseek-v4-1-flash", "agent": "dsh"}
    api.runs["evr_b"] |= {"model": "vendor/gpt-6.1-sol", "agent": "claude-code", "harness": "Writer"}
    ran = se(["--json", "eval", "table", "evr_a", "evr_b"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    root = tmp_path / ".config" / "superevolve" / "comparisons"
    shown = json.loads(with_artifacts(root, read(root, ran.json()["view_id"])))
    assert [one["model"] for one in shown["makes"]] == shown["columns"][1:] == ["DeepSeek V4.1 Flash", "GPT-6.1 Sol"]
    assert [one["harness"] for one in shown["makes"]] == ["DSH", "Claude Code"] and shown["makes"][1]["prompt"] == "Writer"
    assert [model_name(one) for one in ("claude-opus-5-5", "qwen3-8b", "claude-haiku-5-5-20261001")] == ["Claude Opus 5.5", "Qwen3 8B", "Claude Haiku 5.5 20261001"]


def test_runs_stand_alone(tmp_path):
    for more in (["--skill", "naming"], ["--labels", "a", "b"], ["evr_b", "evr_c"], ["saved-task"]):
        assert se(["--json", "eval", "table", "evr_a", *more], home=tmp_path, api=Platform()).code != 0


def test_what_shows_most_comes_first_and_a_cell_takes_ten():
    names = ["notes.py", "data/a.csv", "report.md", "plot.png", ".env", *(f"part{at}.bin" for at in range(9))]
    chosen, left = delivered([(f"artifacts/logs/artifacts/{name}", 1) for name in names] + [("artifacts/manifest.json", 1)])
    assert [name for _path, name in chosen][:3] == ["plot.png", "report.md", "data/a.csv"] and len(chosen) == 10 and left == 4
    assert ".env" not in [name for _path, name in chosen]
    assert delivered([("artifacts/app/chapter.md", 1), ("artifacts/manifest.json", 1)]) == ([("artifacts/app/chapter.md", "app/chapter.md")], 0)


def test_a_reward_that_is_no_share_of_the_marks_is_not_made_one():
    assert (points({"reward": 0.75}), points({"reward": 4}), points({"a": 1, "b": 0}), points(None)) == (75, None, None, None)


def test_checks_with_measured_words_are_one_criterion():
    def told(count):
        return {"verifier/reward_detail.json": json.dumps({"checks": [{"passed": True, "message": f"Length within range, {count} words"}, {"passed": False, "message": "Names the hero"}]})}
    words = {"passed": "yes", "failed": "no", "partly": "partly"}
    names, scores = judged(None, [(told(758), 50), (told(812), 50)], words)
    assert names == ["Length within range", "Names the hero"]
    assert scores[1] == [{"score": 100, "reason": "Length within range, 812 words"}, {"score": 0, "reason": "Names the hero"}]


def test_a_rubric_is_scored_by_the_ids_of_its_items(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "criteria.json").write_text(json.dumps([{"id": "C-1", "title": "t", "match_criteria": "PASS if mutual"}, {"id": "C-2", "match_criteria": "PASS if dated"}]))
    names, scores = judged(tmp_path, [({"verifier/criteria.json": '{"C-1": true, "C-2": false}'}, 50), ({}, None)], {"passed": "yes", "failed": "no", "partly": ""})
    assert names == ["PASS if mutual", "PASS if dated"] and scores == [[{"score": 100, "reason": "yes"}, {"score": 0, "reason": "no"}], None]
    assert judged(tmp_path, [({}, None)], {}) == (names, [None])  # Its judge failed: what it would have checked still shows.


def test_the_reply_the_judge_read_is_the_answer():
    assert said({"agent/trajectory.json": trail("last words"), "verifier/test-stdout.txt": 'score 0.5\ncalls\n{"reply": "judged"}'}) == ("asked", "judged")
    assert said({"agent/trajectory.json": trail("last words")}) == ("asked", "last words")

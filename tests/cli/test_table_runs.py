"""se table show RUN fills a table with the rows the evaluation service reads of a run: no more, and nothing of its own.
How a task, its answer and a verdict are read is the service's, and tested there."""

import asyncio
import io
import json
import tarfile
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from se_fake import FakeApi, error, eval_run, se, trial
from test_se_evolve_accept import SCENARIO as OF_ONE

from superevolve import panel
from superevolve.commands import table_runs
from superevolve.commands.table_runs import model_name, points
from superevolve.comparison import read, with_artifacts
from superevolve.comparison_ratings import rate
from superevolve_sdk import ApiConnectionError, models


def package(tasks):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as archive:
        for name, text in tasks.items():
            info = tarfile.TarInfo(name)
            info.size = len(text.encode())
            archive.addfile(info, io.BytesIO(text.encode()))
    return out.getvalue()


TASKS = {
    "invoice/task.toml": "", "invoice/tests/test.sh": "pytest /tests/test_out.py -rA\n", "invoice/solution/table.xlsx": "PK",
    "sum/task.toml": "", "sum/tests/test.sh": "check /app/answer.txt\n",
}


LONG = "line\n" * 1000


def shown(name, text, path=None, cut=False):
    return {"name": name, "size": len(text), "text": text[:2000] if cut else text, "cut": cut, "path": path}


def side(run, trial_id, reply="", files=(), scores=None):
    return {"eval_run_id": run, "trial_id": trial_id, "reply": reply, "files": list(files), "files_total": len(files), "scores": scores and [{"score": score, "reason": reason} for score, reason in scores]}


def standard(reply="", files=(), run=None, trial_id=None, requirement=None):
    return {"reply": reply, "requirement": requirement, "files": list(files), "files_total": len(files), "eval_run_id": run, "trial_id": trial_id}


def rows():
    return {
        "invoice": {"task_id": "invoice", "title": "Invoices", "opening": "Find fraud", "type": "Office", "asked": "# Find fraud\n\nWrite report.json",
                    "standard": standard(files=[shown("report.json", '{"fraud": 1}\n'), {**shown("table.xlsx", "PK", "solution/table.xlsx"), "text": None}]),
                    "criteria": [{"text": "The report is there.", "negated": False}, {"text": "The report invents a number.", "negated": True}],
                    "runs": {"evr_a": side("evr_a", "tr_invoice", "Report written", [shown("report.md", LONG, "artifacts/report.md", cut=True)], [(50, ""), (0, "PO number mismatch on page 4")]),
                             "evr_b": side("evr_b", "tr_invoice", "Done", [], [(100, ""), (100, "")])}},
        "sum": {"task_id": "sum", "title": None, "opening": "Add the numbers", "type": None, "asked": "Add the numbers", "standard": standard("42", run="evr_o", trial_id="tr_sum"), "criteria": [],
                "runs": {"evr_a": side("evr_a", "tr_sum", "42"), "evr_b": side("evr_b", "tr_sum")}},
    }


class Platform(FakeApi):
    """Two runs of two tasks."""

    def __init__(self, **changes):
        super().__init__()
        self.runs = {"evr_a": eval_run("evr_a", state="finished", settled=True, finished=2, run_type="agent", model="m-1"),
                     "evr_b": eval_run("evr_b", state="finished", settled=True, finished=2, run_type="agent", model="m-2")}
        self.trials = {"evr_a": [trial("invoice", 0), trial("sum", 1)], "evr_b": [trial("invoice", 1), trial("sum", None, error_type="AgentTimeoutError")]}
        self.files = {("evr_a", "invoice"): {"artifacts/report.md": LONG}, ("evr_a", "sum"): {"agent/trajectory.json": "{}", "verifier/reward.txt": "1", "artifacts/big.bin": "x"}}
        self.rows = rows()
        self.asked = []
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
            if parts[3:] == ["rows"]:
                self.asked.append(dict(request.url.params))
                order = [one for one in (request.url.params.get("against"), run) if one]
                return httpx.Response(200, json={"rows": [{**self.rows[case], "runs": [self.rows[case]["runs"][one] for one in order]} for case in request.url.params["tasks"].split(",")]})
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
    root = home / ".config" / "superevolve" / "tables"
    return {row["case"]: row for row in (dict(row, case=case) for case, row in zip(["invoice", "sum"], json.loads(with_artifacts(root, read(root, ran.json()["view_id"])))["rows"], strict=True))}


def test_two_runs_fill_the_whole_table(tmp_path, opened):
    ran = se(["--json", "table", "show", "evr_a", "evr_b"], home=tmp_path, api=Platform())
    assert ran.code == 0, ran.err
    assert ran.json()["task_id"] == "bench-v1" and len(opened) == 1
    assert ran.json()["ready"] is True and {what: one["first"] for what, one in ran.json()["optional"].items()} == {"criteria": ["sum"], "score": ["sum.after"], "scores": ["sum.before"]}
    assert json.loads(read(tmp_path / ".config" / "superevolve" / "tables", ran.json()["view_id"]))["columns"][1:] == ["M 1", "M 2"]
    rows = rows_of(tmp_path, ran)
    invoice, total = rows["invoice"], rows["sum"]
    assert (invoice["original"], invoice["type"], invoice["task"]) == ("Invoices", "Office", "# Find fraud\n\nWrite report.json")
    assert invoice["criteria"] == ["The report is there.", "Must not be so: The report invents a number."]
    before, after = invoice["before_output"], invoice["after_output"]
    assert [(file["name"], file["size"]) for file in before["files"]] == [("report.md", len(LONG))] and before["score"] == 0  # All of it, though the row has its opening alone.
    assert before["scores"] == [{"score": 50, "reason": "Partly met"}, {"score": 0, "reason": "PO number mismatch on page 4"}]
    assert "files" not in after and after["reply"] == "Done" and after["scores"][1] == {"score": 100, "reason": "Passed"}
    assert [file["name"] for file in invoice["standard_output"]["files"]] == ["report.json", "table.xlsx"]  # One in words, one from the task's package.
    assert total["standard_output"] == {"files": [], "reply": "42"} and "criteria" not in total and total["before_output"]["score"] == 100
    unread = ran.json()["to_read"]
    assert list(unread) == ["sum"] and unread["sum"]["lacks"] == ["criteria", "scores.before"]  # Nothing is asked of a side that has no score.
    folder = Path(unread["sum"]["folder"])
    assert (folder / "tests/test.sh").read_text() == "check /app/answer.txt\n" and sorted(path.name for path in (folder / "before").rglob("*") if path.is_file()) == ["reward.txt", "trajectory.json"]
    assert "score" not in total["after_output"]  # It timed out: there is no score to make up.
    assert ran.json()["files"]["without"] == {"criteria": {"count": 1, "first": ["sum"]}, "score": {"count": 1, "first": ["sum.after"]}, "item_scores": {"count": 1, "first": ["sum.before"]}}


def test_criteria_and_answers_written_over_stay_when_the_run_is_read_again(tmp_path, opened):
    first = se(["--json", "table", "show", "evr_a"], home=tmp_path, api=Platform())
    assert first.code == 0, first.err
    assert first.json()["files"]["not_run"] == 2  # The other side is for the next run.
    (tmp_path / "mine.json").write_text(json.dumps({"rows": [{"case": "sum", "criteria": ["The sum is 42"], "standard": {"reply": "forty-two"},
                                                         "before": {"score": 100, "scores": [{"score": 100, "reason": "42"}]}}]}))
    assert se(["--json", "table", "show", "mine.json", "--task", "bench-v1"], home=tmp_path, api=Platform()).code == 0
    again = se(["--json", "table", "show", "evr_a", "evr_b"], home=tmp_path, api=Platform())
    assert again.code == 0, again.err
    rows = rows_of(tmp_path, again)
    assert "to_read" not in again.json() and rows["sum"]["before_output"]["scores"] == [{"score": 100, "reason": "42"}]  # Nothing is asked twice.
    assert rows["sum"]["criteria"] == ["The sum is 42"] and rows["sum"]["standard_output"]["reply"] == "forty-two"
    assert len(rows["invoice"]["criteria"]) == 2 and len(rows["invoice"]["before_output"]["scores"]) == 2


def test_a_benchmark_whose_tasks_are_not_given_out_still_shows_its_runs(tmp_path, opened):
    api = Platform(package=None)
    for row in api.rows.values():
        row["standard"] = None
    ran = se(["--json", "table", "show", "evr_a", "evr_b"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    assert ran.json()["tasks_read"] is False and "standard_output" not in rows_of(tmp_path, ran)["invoice"]
    assert api.asked == [{"tasks": "invoice,sum", "against": "evr_a"}]  # One request, the earlier run on the left.


def test_a_task_with_no_single_answer_says_what_to_hand_in(tmp_path, opened):
    api = Platform()
    api.rows["sum"]["standard"] = standard(requirement="A plan")
    ran = se(["--json", "table", "show", "evr_a"], home=tmp_path, api=api)
    assert rows_of(tmp_path, ran)["sum"]["standard_output"]["reply"] == "What to hand in (no single answer is the right one)\n\nA plan"


def test_a_cell_takes_ten_files_and_says_how_many_more_there_are(tmp_path, opened):
    api = Platform()
    api.rows["sum"]["runs"]["evr_a"] = {**side("evr_a", "tr_sum", files=[shown(f"{at}.md", str(at)) for at in range(12)]), "files_total": 50}
    ran = se(["--json", "table", "show", "evr_a"], home=tmp_path, api=api)
    assert len(rows_of(tmp_path, ran)["sum"]["before_output"]["files"]) == 10 and ran.json()["more_files"] == {"sum": 40}


@pytest.mark.parametrize("change,code", [({"holdout": True}, "held_out"), ({"version": 2}, "invalid_input")])
def test_runs_that_make_no_table_are_refused(tmp_path, opened, change, code):
    api = Platform()
    api.runs["evr_b"] = {**api.runs["evr_b"], **change}
    ran = se(["--json", "table", "show", "evr_a", "evr_b"], home=tmp_path, api=api)
    assert ran.code != 0 and ran.error()["code"] == code and not opened


def test_a_table_is_the_same_one_from_the_first_trial_to_the_last(tmp_path, opened):
    api = Platform()
    over, api.rows["sum"]["runs"]["evr_a"] = api.rows["sum"]["runs"]["evr_a"], side("evr_a", None)
    ended, api.trials["evr_a"] = api.trials["evr_a"], [{**api.trials["evr_a"][0], "finished_at": "2026-01-01T00:00:00Z"}]
    done, api.runs["evr_a"] = api.runs["evr_a"], {**api.runs["evr_a"], "settled": False, "state": "running", "task_ids": ["invoice", "sum"]}
    early = se(["--json", "table", "show", "evr_a"], home=tmp_path, api=api)
    assert early.code == 0, early.err
    rows = rows_of(tmp_path, early)
    assert early.json()["running"] is True and rows["invoice"]["before_output"]["score"] == 0
    assert rows["sum"]["before_output"] == {"files": [], "reply": ""} and rows["sum"]["task"] == "Add the numbers"  # Its turn has yet to come.
    api.trials["evr_a"], api.runs["evr_a"], api.rows["sum"]["runs"]["evr_a"] = ended, done, over
    late = se(["--json", "table", "show", "evr_a"], home=tmp_path, api=api)
    assert late.code == 0, late.err
    assert late.json()["view_id"] == early.json()["view_id"] and "running" not in late.json()
    assert rows_of(tmp_path, late)["sum"]["before_output"]["score"] == 100


def test_cells_with_files_alone_are_rated_apart(tmp_path, opened):
    api = Platform()
    for run, left in (("evr_a", "1"), ("evr_b", "2")):
        api.rows["sum"]["runs"][run] = side(run, "tr_sum", files=[shown("answer.txt", left)])
    ran = se(["--json", "table", "show", "evr_a", "evr_b"], home=tmp_path, api=api)
    root = tmp_path / ".config" / "superevolve" / "tables"
    assert rate(root, ran.json()["view_id"], 2, "before", "good") == {"2.before": "good"}


def test_a_column_says_what_produced_it(tmp_path, opened):
    api = Platform()
    api.runs["evr_a"] |= {"model": "deepseek-v4-1-flash", "agent": "dsh"}
    api.runs["evr_b"] |= {"model": "vendor/gpt-6.1-sol", "agent": "claude-code", "harness": "Writer"}
    ran = se(["--json", "table", "show", "evr_a", "evr_b"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    root = tmp_path / ".config" / "superevolve" / "tables"
    shown = json.loads(with_artifacts(root, read(root, ran.json()["view_id"])))
    assert [one["model"] for one in shown["makes"]] == shown["columns"][1:] == ["DeepSeek V4.1 Flash", "GPT-6.1 Sol"]
    assert [one["harness"] for one in shown["makes"]] == ["DSH", "Claude Code"] and shown["makes"][1]["prompt"] == "Writer"
    assert [model_name(one) for one in ("claude-opus-5-5", "qwen3-8b", "claude-haiku-5-5-20261001")] == ["Claude Opus 5.5", "Qwen3 8B", "Claude Haiku 5.5 20261001"]


def test_runs_stand_alone(tmp_path):
    for more in (["--skill", "naming"], ["--labels", "a", "b"], ["evr_b", "evr_c"], ["saved-task"]):
        assert se(["--json", "table", "show", "evr_a", *more], home=tmp_path, api=Platform()).code != 0


def test_a_reward_that_is_no_share_of_the_marks_is_not_made_one():
    assert (points({"reward": 0.75}), points({"reward": 4}), points({"a": 1, "b": 0}), points(None)) == (75, None, None, None)


def test_a_finished_run_becomes_a_column_beside_the_expected_answers(tmp_path, opened, monkeypatch):
    from test_se_draft import write_task

    from superevolve.comparison import directory, versions
    from superevolve.comparison_tasks import task_views
    from superevolve.comparison_workflow import workflow
    say = "#!/usr/bin/env bash\ncat > /app/se-response.json <<'END'\n{\"response\": \"%s\", \"tools\": []}\nEND\n"
    for name in ("invoice", "sum", "late"):
        write_task(tmp_path / "bench", name, say % f"expected {name}")
    assert se(["benchmark", "preview", str(tmp_path / "bench"), "--json"], home=tmp_path, api=None).code == 0
    root, api, posted, files = directory(tmp_path), Platform(), [], []
    handle = api.handle
    (tmp_path / "naming").mkdir()
    (tmp_path / "naming/SKILL.md").write_text("---\nname: naming\ndescription: d\nversion: 10\n---\nName it.\n")

    def served(request):
        if request.method == "POST" and request.url.path == "/v1/harnesses/candidates":
            return httpx.Response(201, json={"candidate_id": "0123456789abcdef", "sha256": "0" * 64, "file_count": 3, "detected_agent": "codex", "mounted_at": "/harness"})
        if request.url.path == "/v1/benchmarks/bench/questions":
            return httpx.Response(200, json={"questions": [{"name": name, "files": files} for name in ("invoice", "sum", "late")]})
        if request.method == "POST" and request.url.path == "/v1/eval-runs":
            posted.append(json.loads(request.content))
            return httpx.Response(202, json=api.runs["evr_a"])
        return handle(request)
    monkeypatch.setattr(api, "handle", served)
    monkeypatch.setattr("superevolve.commands.questions.bring_together", lambda *_args, **_more: True)
    api.runs["evr_a"]["harness"] = "0123456789abcdef"
    run = ["--json", "eval", "run", "bench", "--harness", "codex", "-m", "m-1", "--skill", str(tmp_path / "naming")]
    refused = se(run, home=tmp_path, api=api)
    assert refused.error()["code"] == "materials_missing" and not posted
    files.append({"path": "environment/Dockerfile"})
    ran = se(run, home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    assert (posted[0]["benchmark"], posted[0]["harness"], posted[0]["agent"]) == ({"name": "bench"}, "0123456789abcdef", {"name": "codex", "model": "m-1"})
    shown = ran.json()["table"]
    assert shown["task_id"] == "bench"
    assert workflow(root, "bench", task_views(versions(root), "bench"))["source"] == shown["view_id"]  # It opens with what was just run.
    page = with_artifacts(root, read(root, shown["view_id"]))
    data = json.loads(page)
    found = dict(zip(data["case_ids"], data["rows"], strict=True))
    assert [found[one]["before"] for one in ("invoice", "sum", "late")] == ["expected invoice", "expected sum", "expected late"]
    assert found["sum"]["after"] == "42" and found["sum"]["after_output"]["score"] == 100 and found["late"]["after"] == "—"
    assert (data["makes"][1]["prompt"], data["makes"][1]["model"]) == ("naming 10", "M 1")


@pytest.mark.parametrize("change", [{"type": "oracle"}, {"settled": False, "state": "running", "task_ids": ["invoice", "sum"]}])
def test_looking_at_a_run_makes_no_second_benchmark_of_its_questions(tmp_path, opened, change):
    from test_se_draft import write_task

    from superevolve.comparison import directory
    from superevolve.comparison_work import unsent
    for name in ("invoice", "sum"):
        write_task(tmp_path / "bench", name, "#!/usr/bin/env bash\necho x > /app/answer.txt\n")
    assert se(["benchmark", "preview", str(tmp_path / "bench"), "--json"], home=tmp_path, api=None).code == 0
    root, api = directory(tmp_path), Platform()
    before = unsent(root)
    api.runs["evr_a"] |= change
    ran = se(["--json", "table", "show", "evr_a"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    assert (ran.json()["task_id"], ran.json()["kept"]) == ("bench", False) and len(opened) == 2  # The first is the preview.
    assert unsent(root) == before == ["bench"]  # Nothing else is to be sent.


def test_two_runs_of_a_benchmark_are_two_columns_of_its_table(tmp_path, opened):
    from test_se_draft import write_task

    from superevolve.comparison import directory, versions
    from superevolve.comparison_tasks import task_views
    for name in ("invoice", "sum"):
        write_task(tmp_path / "bench", name, "#!/usr/bin/env bash\necho x > /app/answer.txt\n")
    assert se(["benchmark", "preview", str(tmp_path / "bench"), "--json"], home=tmp_path, api=None).code == 0
    ran = se(["--json", "table", "show", "evr_a", "evr_b"], home=tmp_path, api=Platform())
    assert ran.code == 0, ran.err
    assert ran.json()["task_id"] == "bench" and "kept" not in ran.json()
    shown = {run["id"] for view in task_views(versions(directory(tmp_path)), "bench") for run in view["runs"]}
    assert {"evr_a", "evr_b"} <= shown


def test_what_a_table_says_has_the_files_and_the_scores_of_an_evaluation(tmp_path, opened):
    from test_se_draft import write_task
    for name in ("invoice", "sum"):
        write_task(tmp_path / "bench", name, "#!/usr/bin/env bash\ncat > /app/report.md <<'END'\nright\nEND\n")
    assert se(["benchmark", "preview", str(tmp_path / "bench"), "--json"], home=tmp_path, api=None).code == 0
    assert se(["--json", "table", "show", "evr_a"], home=tmp_path, api=Platform()).code == 0
    told = se(["--json", "table", "show", "bench"], home=tmp_path, api=Platform())
    assert told.code == 0, told.err
    invoice, total = told.json()["table"]["rows"]
    assert invoice["standard"]["text"] == "right"
    assert (file := invoice["actual"][0]["files"][0])["name"] == "report.md" and len(file["head"]) == 300 and invoice["actual"][0]["score"] == 0  # Nothing is not the same as 0.
    assert total["actual"][0]["text"] == "42" and total["actual"][0]["score"] == 100


def test_a_benchmark_run_a_split_at_a_time_is_one_column(tmp_path, opened):
    from test_se_draft import write_task

    from superevolve.comparison import directory, versions
    from superevolve.comparison_tasks import task_views
    from superevolve.comparison_workflow import save_workflow, workflow
    for name in ("invoice", "sum"):
        write_task(tmp_path / "bench", name, "#!/usr/bin/env bash\ncat > /app/se-response.json <<'END'\n{\"response\": \"x\", \"tools\": []}\nEND\n")
    assert se(["benchmark", "preview", str(tmp_path / "bench"), "--json"], home=tmp_path, api=None).code == 0
    root, api = directory(tmp_path), Platform()
    views = task_views(versions(root), "bench")
    plan = workflow(root, "bench", views)
    save_workflow(root, "bench", {**{key: value for key, value in plan.items() if key not in ("revision", "revisions")}, "benchmark": "bench@0.1.0"}, views)
    api.runs["evr_b"] |= {"model": "m-1"}
    api.trials = {"evr_a": [trial("invoice", 0)], "evr_b": [trial("sum", 1)]}
    api.rows["sum"]["runs"]["evr_b"] = side("evr_b", "tr_sum", "42")

    def after(run):
        ran = se(["--json", "table", "show", run], home=tmp_path, api=api)
        assert ran.code == 0, ran.err
        data = json.loads(with_artifacts(root, read(root, ran.json()["view_id"])))
        return ran.json()["view_id"], [dict(zip(data["case_ids"], data["rows"], strict=True))[case]["after"] for case in ("invoice", "sum")]
    assert after("evr_a")[1] == ["Report written", "—"]
    both = after("evr_b")
    assert both[1] == ["Report written", "42"] and after("evr_a") == both  # In whichever order, and as often as asked.
    api.runs["evr_c"], api.trials["evr_c"], api.rows["sum"]["runs"]["evr_c"] = {**api.runs["evr_b"], "eval_run_id": "evr_c", "model": "m-2"}, [trial("sum", 1)], side("evr_c", "tr_sum", "43")
    assert after("evr_c")[1] == ["—", "43"]  # Another model is another column.


SCENARIO = "scen-0a1b2c3d4e"


class Evolved(Platform):
    """Two runs an evolution kept a version by, one it dropped, and one on the questions held out."""

    def handle(self, request):
        parts = request.url.path.strip("/").split("/")
        if parts[:4] != ["molt", "v1", "scenarios", SCENARIO]:
            return super().handle(request)
        job = {"scenario_id": SCENARIO, "state": "succeeded", "split": "dev", "created_at": "2026-12-30T00:00:00Z", "task_ids": None}
        at = {"scenario_id": SCENARIO, "model": "ark/a", "benchmark": "bench", "primary_score": 0.5}
        what = {(): {**OF_ONE, "id": SCENARIO, "name": "Fraud"},
                ("lineage",): {"head_snapshot_id": "s2", "active_snapshot_id": "s1", "candidates": [], "snapshots": [{**at, "id": f"s{n}", "commit_number": n, "candidate_id": f"c{n}"} for n in (1, 2)]},
                ("eval-jobs",): {"eval_jobs": [{**job, "id": "j0", "candidate_id": "c1", "external_job_id": "evr_few", "created_at": "2026-12-29T00:00:00Z"},
                                               {**job, "id": "j1", "candidate_id": "c1", "external_job_id": "evr_a"},
                                               {**job, "id": "j2", "candidate_id": "c2", "external_job_id": "evr_b"},
                                               {**job, "id": "j3", "candidate_id": "dropped", "external_job_id": "evr_x"},
                                               {**job, "id": "j4", "candidate_id": "c2", "external_job_id": "evr_h", "split": "test"}]}}
        return httpx.Response(200, json=what[tuple(parts[4:])])


def test_each_version_an_evolution_kept_is_a_column(tmp_path, opened):
    api = Evolved()
    api.runs["evr_few"] = eval_run("evr_few", state="finished", settled=True, finished=1, total=1, run_type="agent", model="m-1")
    ran = se(["--json", "table", "show", SCENARIO], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    page = json.loads(read(tmp_path / ".config" / "superevolve" / "tables", ran.json()["view_id"]))
    assert [run["id"].partition("-")[0] for run in page["runs"]] == ["evr_a", "evr_b"] and len(opened) == 1
    assert page["columns"][1:] == ["Fraud version 1", "Fraud version 2"]
    assert not [one for one in api.sent if "evr_h" in one.url.path or "evr_x" in one.url.path]
    assert se(["table", "show", SCENARIO, "--title", "x"], home=tmp_path, api=api).code == 2


def test_a_package_cut_off_on_its_way_is_asked_for_again(tmp_path, monkeypatch):
    asked = []

    async def cut(client, name, out, version=None):
        asked.append(name)
        if len(asked) < 3:
            raise ApiConnectionError("cut off")
        out.write_bytes(package(TASKS))

    monkeypatch.setattr(table_runs, "download_dataset", cut)
    run = SimpleNamespace(benchmark="bench", version=1)
    assert set(asyncio.run(table_runs.packages(None, run, tmp_path))) == {"invoice", "sum"} and len(asked) == 3


def test_a_file_asked_for_and_not_handed_in_is_said():
    told = table_runs.cell(models.EvalTrial.from_dict(trial("t", 0.0)), [], {"reply": "", "scores": None, "missing": ["opening.md"]})
    assert told["files"] == [] and "did not hand in opening.md" in told["note"] and told["score"] == 0

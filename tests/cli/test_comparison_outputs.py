"""What a run produced is shown in its cell, kept apart from the page and served to it alone."""

import io
import json
import struct
import threading
import zipfile

import httpx
import pytest
from se_fake import FakeApi, se

from superevolve import cli, comparison_translate, panel
from superevolve.comparison import (
    identity,
    read,
    save,
    snapshot,
    versions,
    with_artifacts,
)
from superevolve.comparison_arrays import table_of
from superevolve.comparison_check import look, worded
from superevolve.comparison_outputs import attach_files, count, find, outputs, part_of
from superevolve.comparison_tasks import link_task
from superevolve.errors import CliError

CASES = ["one", "two"]


def table(root, after="B", runs=True):
    rows = [{"original": f"task {case}", "before": "score 95", "after": f"score {after}"} for case in CASES]
    page, _ = snapshot({"title": "Plots", "columns": ["Task", "A", after], "rows": rows, **({"case_ids": CASES, "runs": [{"id": "run-A"}, {"id": f"run-{after}"}]} if runs else {})})
    save(root, page, task="plots")
    link_task(root, page, "plots", "Plots")
    return identity(page)


def test_a_run_keeps_its_files_in_every_table_that_shows_it(tmp_path):
    root, view, other = tmp_path / "store", table(tmp_path / "store"), table(tmp_path / "store", "C")
    (tmp_path / "plot.png").write_bytes(b"\x89PNG\0")
    (tmp_path / "data.csv").write_text("x,y\n1,2\n")
    before = read(root, view)
    attach_files(root, view, {"rows": [{"case": "two", "before": {"files": ["plot.png", {"path": "data.csv", "name": "results/data.csv"}], "score": 95.5, "note": "10 s", "reply": ""}, "after": {"files": []}}]}, tmp_path)
    assert read(root, view) == before  # The table itself is never rewritten.
    row = json.loads(with_artifacts(root, before))["rows"][1]
    assert [file["kind"] for file in row["before_output"]["files"]] == ["image", "table"]
    assert row["before_output"]["score"] == 95.5 and row["after_output"]["files"] == []
    assert row["before_output"]["files"][1]["head"] == "x,y\n1,2\n" and "sha256" not in row["before_output"]["files"][0]
    found = count(root, view, 2)
    assert (found["cells"], found["with_files"], found["not_kept"] + found["not_run"]) == (4, 1, 1)
    assert list(outputs(root, other)) == ["2.before"]
    attach_files(root, view, {"rows": [{"row": 1, "after": {"files": ["data.csv"]}}]}, tmp_path)
    assert set(outputs(root, view)) == {"2.before", "2.after", "1.after"}


def test_a_table_without_runs_keeps_files_by_cell(tmp_path):
    root, view = tmp_path / "store", table(tmp_path / "store", runs=False)
    (tmp_path / "a.txt").write_text("x" * 5000)
    attach_files(root, view, {"rows": [{"row": 2, "after": {"files": ["a.txt"]}}]}, tmp_path)
    assert len(outputs(root, view)["2.after"]["files"][0]["head"]) == 1200


@pytest.mark.parametrize("row", [{}, {"row": 1}, {"row": 3, "before": {"files": []}}, {"case": "none", "before": {"files": []}}, {"row": True, "before": {"files": []}},
                                 {"row": 1, "before": {"files": ["missing.png"]}}, {"row": 1, "before": {"files": [{"path": "a.txt", "name": "../a.txt"}]}},
                                 {"row": 1, "before": {"files": ["a.txt", "a.txt"]}}, {"row": 1, "before": {"files": ["a.txt"], "score": 101}},
                                 {"row": 1, "before": {"files": [], "extra": 1}}, {"row": 1, "before": ["a.txt"]}])
def test_nothing_is_kept_when_one_cell_is_wrong(tmp_path, row):
    root, view = tmp_path / "store", table(tmp_path / "store")
    (tmp_path / "a.txt").write_text("a")
    with pytest.raises(CliError):
        attach_files(root, view, {"rows": [{"row": 2, "after": {"files": ["a.txt"]}}, row]}, tmp_path)
    assert outputs(root, view) == {} and not (root / "files").exists()


def test_the_page_gets_the_files_set_apart_from_it(tmp_path):
    root, view = tmp_path / "store", table(tmp_path / "store")
    (tmp_path / "plot.png").write_bytes(b"\x89PNG\0")
    (tmp_path / "clip.mp4").write_bytes(bytes(range(256)))
    (tmp_path / "say.MP3").write_bytes(b"ID3\0")
    (tmp_path / "index.html").write_text('<img src="img/plot.png"><img src="https://example.org/a.png"><script>1</script>')
    attach_files(root, view, {"rows": [{"row": 1, "before": {"files": ["index.html", {"path": "plot.png", "name": "img/plot.png"}, "clip.mp4", "say.MP3"]}}]}, tmp_path)
    assert outputs(root, view)["1.before"]["files"][3]["kind"] == "audio"
    server = panel.Panel({"secret": "s", "comparison": read(root, view), "archive": str(root)})
    threading.Thread(target=server.serve_forever, daemon=True).start()
    site, base = f"http://127.0.0.1:{server.server_port}", f"/api/comparison/files/{view}/1/before/"
    try:
        assert httpx.get(site + base + "clip.mp4").status_code == 403
        with httpx.Client(base_url=site, cookies={f"se_panel_{server.server_port}": "s"}) as client:
            page = client.get(base + "index.html")
            policy = page.headers["content-security-policy"]
            assert policy.startswith("sandbox allow-scripts;") and "allow-same-origin" not in policy and "connect-src" not in policy
            assert 'src="data:image/png;base64,' in page.text and "https://example.org/a.png" in page.text
            assert client.get(base + "img/plot.png").headers["content-type"] == "image/png"
            part = client.get(base + "clip.mp4", headers={"range": "bytes=10-19"})
            assert part.status_code == 206 and part.content == bytes(range(10, 20)) and part.headers["content-range"] == "bytes 10-19/256"
            assert client.get(base + "clip.mp4").content == bytes(range(256))
            assert client.get(base + "say.MP3").headers["content-type"] == "audio/mpeg"
            for bad in ("none.png", "../../../tasks/plots.json", "..%2F..%2Ftasks%2Fplots.json"):
                assert client.get(base + bad).status_code == 404
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("asked, part", [("bytes=0-", (0, 9)), ("bytes=-3", (7, 9)), ("bytes=5-99", (5, 9)), ("bytes=10-", None), ("bytes=-", None), ("bytes=1-2,4-5", None), (None, None)])
def test_a_range_is_one_part_of_the_file(asked, part):
    assert part_of(asked, 10) == part


def test_the_command_puts_files_in_and_says_how_many_cells_have_them(tmp_path, monkeypatch):
    monkeypatch.setattr(panel, "comparison_link", lambda *args, **kwargs: "http://127.0.0.1:1234/console/panel.html")

    def run(*args):
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(["--json", "table", "show", *args], cwd=tmp_path, home=tmp_path, environ={"LC_ALL": "en"}, stdout=out, stderr=err)
        return code, json.loads(out.getvalue() or err.getvalue())
    rows = [{"original": case, "before": "score 1", "after": "score 2"} for case in CASES]
    (tmp_path / "t.json").write_text(json.dumps({"title": "Plots", "columns": ["Task", "A", "B"], "rows": rows}))
    (tmp_path / "work").mkdir()
    (tmp_path / "work/a.txt").write_text("done")
    (tmp_path / "work/files.json").write_text(json.dumps({"rows": [{"row": 1, "before": {"files": ["a.txt"]}}]}))
    code, saved = run("t.json", "--task", "plots")
    assert code == 0 and saved["files"]["without"]["standard"] == {"count": 2, "first": ["#1", "#2"]}
    code, attached = run("work/files.json", "--task", "plots")
    assert code == 0 and attached["files"]["with_files"] == 1 and attached["view_id"] == saved["view_id"]
    (tmp_path / "work/files.json").write_text(json.dumps({"view": "0" * 64, "rows": [{"row": 1, "before": {"files": []}}]}))
    assert run("work/files.json", "--task", "plots")[0] != 0
    assert run("work/files.json")[0] != 0  # Which table it adds to is not said.


def test_runs_and_questions_are_shown_under_the_words_a_person_reads(tmp_path):
    root, view, other = tmp_path / "store", table(tmp_path / "store"), table(tmp_path / "store", "C")
    (tmp_path / "prompt.md").write_text("Find $x$ in the data\n")
    before = read(root, view)
    attach_files(root, view, {"runs": [{"id": "run-A", "name": "DSH", "about": "no skills"}],
                              "rows": [{"case": "two", "task": "prompt.md", "type": "Physics"}]}, tmp_path)
    assert read(root, view) == before
    page = json.loads(with_artifacts(root, before))
    assert page["columns"] == ["Task", "DSH", "B"] and page["about"] == ["no skills", None]
    assert [page["rows"][1][key] for key in ("task", "type")] == ["Find $x$ in the data", "Physics"]
    assert "type" not in page["rows"][0] and page["rows"][1]["original"] == "task two"
    # The same run and question in the task's other table, and in the list the records are picked from.
    assert json.loads(with_artifacts(root, read(root, other)))["columns"] == ["Task", "DSH", "C"]
    assert {one["id"]: one["columns"][1] for one in versions(root)} == {view: "DSH", other: "DSH"}


@pytest.mark.parametrize("given", [
    {"runs": [{"id": "other", "name": "a", "about": "b"}]}, {"runs": [{"id": "run-A", "name": "a"}]}, {"runs": {}},
    {"rows": [{"row": 1, "type": " "}]}, {"rows": [{"row": 1, "task": "missing.md"}]}, {"rows": [{"row": 1}]},
])
def test_names_that_say_nothing_are_refused(tmp_path, given):
    root, view = tmp_path / "store", table(tmp_path / "store")
    with pytest.raises(CliError):
        attach_files(root, view, given, tmp_path)
    assert not (root / "tables").exists()


def test_a_text_is_translated_once_and_a_failure_is_not_kept(tmp_path, monkeypatch):
    asked, place = [], {"eval": "https://eval.test", "key": "k", "workspace": "w"}
    replies = [httpx.Response(404, json={"error": {"code": "not_found"}}), httpx.Response(402, json={"error": {"code": "insufficient_credits"}}),
               httpx.Response(502, text="<html>"), httpx.Response(200, json={"text": "求 $x$", "model": "m"})]

    def post(url, **kwargs):
        asked.append((url, kwargs["json"]))
        return replies[len(asked) - 1]

    monkeypatch.setattr(comparison_translate.httpx, "post", post)
    assert comparison_translate.translate(tmp_path, "Find $x$", {}) == {"code": "unauthorized"}
    assert [comparison_translate.translate(tmp_path, "Find $x$", place) for _ in range(5)] == [
        {"code": "not_offered"}, {"code": "insufficient_credits"}, {"code": "unavailable"}, {"text": "求 $x$"}, {"text": "求 $x$"}]
    assert asked == [("https://eval.test/v1/translations", {"text": "Find $x$"})] * 4
    # Each language is kept apart.
    replies.append(httpx.Response(200, json={"text": "x を求めよ", "model": "m"}))
    assert [comparison_translate.translate(tmp_path, "Find $x$", place, "ja") for _ in range(2)] == [{"text": "x を求めよ"}] * 2
    assert asked[4:] == [("https://eval.test/v1/translations", {"text": "Find $x$", "to": "ja"})]


def array(kind, shape, data, fortran=False):
    told = repr({"descr": kind, "fortran_order": fortran, "shape": shape}).encode()
    return b"\x93NUMPY\x01\x00" + len(told).to_bytes(2, "little") + told + data


def test_the_standard_answer_belongs_to_the_question_and_every_table_shows_it(tmp_path):
    root, view, other = tmp_path / "store", table(tmp_path / "store"), table(tmp_path / "store", "C")
    (tmp_path / "ref.csv").write_text("x,y\n1,2\n")
    attach_files(root, view, {"rows": [{"case": "two", "standard": {"files": ["ref.csv"]}}]}, tmp_path)
    for one in (view, other):
        row = json.loads(with_artifacts(root, read(root, one)))["rows"][1]
        assert row["standard_output"]["files"][0]["url"].endswith("/2/standard/ref.csv")
        assert find(root, f"{one}/2/standard/ref.csv")[0].read_text() == "x,y\n1,2\n"
        assert count(root, one, 2)["without"]["standard"] == {"count": 1, "first": ["one"]}
    with pytest.raises(CliError):
        attach_files(root, view, {"rows": [{"case": "one", "standard": {"files": []}}]}, tmp_path)


def test_numbers_are_read_from_an_array_and_objects_are_not_loaded(tmp_path):
    def shown(data, name="a.npy"):
        (tmp_path / name).write_bytes(data)
        return table_of(tmp_path / name)

    values = struct.pack("<6d", 1, 2.5, 3, 4, 5, 6)
    assert shown(array("<f8", (2, 3), values)) == "2 × 3,0,1,2\n0,1,2.5,3\n1,4,5,6\n"
    assert shown(array("<f8", (2, 3), values, fortran=True)) == "2 × 3,0,1,2\n0,1,3,5\n1,2.5,4,6\n"
    assert shown(array("<c16", (1,), values[:16])) == "1,\n0,1+2.5i\n"
    assert shown(array("|b1", (2,), b"\1\0")) == "2,\n0,True\n1,False\n"
    assert shown(array("<U2", (), "ok".encode("utf-32-le"))) == "1\nok\n"
    assert shown(array("|O", (1,), b"cos\nsystem\n")) is None
    assert shown(array("<f8", (9,), values)) is None  # Cut short.
    assert shown(b"text") is None
    with zipfile.ZipFile(tmp_path / "b.npz", "w") as kept:
        kept.writestr("mass.npy", array("<f8", (2, 3), values))
    assert table_of(tmp_path / "b.npz") == ',,\nmass,2 × 3,1  2.5  3\n'


def test_the_judge_s_criteria_and_what_each_run_got_for_them(tmp_path):
    root, view = tmp_path / "store", table(tmp_path / "store")
    scores = [{"score": 100, "reason": "All there"}, {"score": 40.5, "reason": "Error 0.08"}]
    attach_files(root, view, {"rows": [{"case": "one", "criteria": ["The files are there", "The error is under 0.01"], "after": {"files": [], "score": 70, "scores": scores}}]}, tmp_path)
    row = json.loads(with_artifacts(root, read(root, view)))["rows"][0]
    assert row["criteria"] == ["The files are there", "The error is under 0.01"] and row["after_output"]["scores"] == scores
    assert count(root, view, 2)["without"]["criteria"] == {"count": 1, "first": ["two"]}
    # A later run is matched against the criteria the question already has.
    attach_files(root, view, {"rows": [{"case": "one", "before": {"files": [], "scores": scores}}]}, tmp_path)
    for given in ({"criteria": []}, {"criteria": [""]}, {"criteria": "all"}, {"before": {"files": [], "scores": scores[:1]}}, {"before": {"files": [], "scores": [scores[0], {"score": 101, "reason": "x"}]}},
                  {"before": {"files": [], "scores": [scores[0], {"score": 1, "reason": ""}]}}, {"standard": {"files": [], "scores": scores}}):
        with pytest.raises(CliError):
            attach_files(root, view, {"rows": [{"case": "one", **given}]}, tmp_path)
    with pytest.raises(CliError):
        attach_files(root, view, {"rows": [{"case": "two", "before": {"files": [], "scores": scores}}]}, tmp_path)


def test_what_a_table_lacks_is_named_cell_by_cell(tmp_path):
    root, view = tmp_path / "store", table(tmp_path / "store")
    attach_files(root, view, {"rows": [
        {"case": "one", "before": {"score": 74.2, "note": "The benchmark's own"}, "after": {"files": []}},
        {"case": "two", "before": {"files": [], "score": 0, "note": "Timed out"}},
    ]}, tmp_path)
    found = count(root, view, 2)
    assert (found["not_run"], found["not_kept"]) == (1, 1)
    assert found["without"]["score"] == {"count": 1, "first": ["two.after"]}
    assert found["without"]["item_scores"] == {"count": 2, "first": ["one.before", "two.before"]}
    rows = json.loads(with_artifacts(root, read(root, view)))["rows"]
    # A cell given only its score, or why it has none, keeps the words it has.
    attach_files(root, view, {"rows": [{"case": "two", "after": {"note": "The run failed"}}]}, tmp_path)
    assert count(root, view, 2)["without"]["score"] == {"count": 1, "first": ["two.after"]} and count(root, view, 2)["not_run"] == 1
    assert rows[0]["before_output"] == {"score": 74.2, "note": "The benchmark's own"} and rows[0]["before"]
    with pytest.raises(CliError):
        attach_files(root, view, {"rows": [{"case": "one", "before": {"reply": "neither files, a score nor a note"}}]}, tmp_path)


def marks(*given):
    return [{"score": one, "reason": "seen"} for one in given]


@pytest.mark.parametrize(("criteria", "scores", "total", "said"), [
    (["Right (60 points)", "Clear (40 points)"], marks(100, 50), 80, None),
    (["Right (60 points)", "Clear (40 points)"], marks(100, 50), 70, "add up to 80"),
    (["Right", "Clear"], marks(0, 50), 90, "outside its items"),
    (["Right", "Clear"], marks(100, 0), 100, "item 2 is not"),
    (["Right", "Clear"], marks(100, 0), 0, None),
    (["Right (100 points)", "Cap: 49 when the count is wrong"], marks(90, 49), 49, None),
    (["Right (100 points)", "Cap: 49 when the count is wrong"], marks(90, 100), 49, "outside its items"),
    (["Every check of test_out.py passes"], marks(100), 100, "written in code"),
    (["Right", "Clear"], marks(100, None), 0, None),
    (["Right", "Clear"], marks(0, None), 100, "outside its items"),
    (["The answer has:\n```\nimport os\n```"], marks(100), 100, None)])
def test_what_does_not_hold_together_is_told_and_kept(tmp_path, criteria, scores, total, said):
    root, view = tmp_path / "store", table(tmp_path / "store")
    attach_files(root, view, {"rows": [{"case": "one", "criteria": criteria, "before": {"score": total, "scores": scores}}]}, tmp_path)
    lacks, odd = look(root, view)
    assert [said in one["problem"] for one in odd] == ([True] if said else [])
    assert lacks == {"one": ["standard"], "two": ["standard", "criteria"]}


def test_the_name_of_a_test_is_not_words():
    assert not worded(["TestOut::test_exists"]) and not worded(["check[1]"]) and not worded([])
    assert worded(["Correctness"]) and worded(["平均手续费等于 0.120132"])


def ran(run, **make):
    return {"id": run, "make": {"prompt": "none", "model": "M", "harness": "H", **make}}


def test_a_table_without_words_is_filled_and_read_back_by_row(tmp_path, monkeypatch):
    monkeypatch.setattr(panel, "comparison_link", lambda *_, **__: "http://127.0.0.1:1/")
    (tmp_path / "t.json").write_text(json.dumps({"title": "Slides", "columns": ["Task", "A", "B"], "case_ids": ["one"], "runs": [ran("a"), ran("b")],
                                                 "rows": [{"original": "Make slides", "before": "", "after": "Done"}]}))
    (tmp_path / "f.json").write_text(json.dumps({"rows": [{"case": "one", "criteria": ["Clear"], "before": {"files": [], "score": 50, "scores": marks(50), "note": "Not kept"}}]}))
    api = FakeApi()
    assert se(["--json", "table", "show", "t.json", "--task", "slides"], home=tmp_path, api=api).code == 0
    put = se(["--json", "table", "show", "f.json", "--task", "slides"], home=tmp_path, api=api)
    assert put.code == 0 and put.json()["to_check"] == {"count": 0, "first": []}
    row = se(["--json", "table", "review", "slides", "1"], home=tmp_path, api=api).json()
    assert (row["case"], row["criteria"], row["after"]) == ("one", ["Clear"], "Done")
    assert row["before_output"] == {"files": [], "score": 50, "scores": marks(50), "note": "Not kept", "reply": ""}
    assert se(["--json", "table", "review", "slides", "2"], home=tmp_path, api=api).code == 2
    assert se(["--json", "table", "review", "slides", "1", "--rate", "good"], home=tmp_path, api=api).code == 2  # Rating still takes a table with a standard column.


def test_a_draft_is_corrected_and_what_was_rated_is_not(tmp_path, monkeypatch):
    monkeypatch.setattr(panel, "comparison_link", lambda *_, **__: "http://127.0.0.1:1/")
    api, root = FakeApi(), tmp_path / ".config" / "superevolve" / "comparisons"

    def put(cases, *more, words="Done", runs=("a", "b")):
        (tmp_path / "t.json").write_text(json.dumps({"title": "Desk", "columns": ["Task", "A", "B"], "case_ids": cases, "runs": [ran(one) for one in runs],
                                                     "rows": [{"original": case, "before": words, "after": words} for case in cases]}))
        return se(["--json", "table", "show", "t.json", "--task", "desk", *more], home=tmp_path, api=api)

    first = put(["one"])
    assert first.code == 0
    refused = put(["one", "two"], words="Fixed")
    assert refused.code == 2 and "--redraft" in refused.err
    again = put(["one", "two"], "--redraft", words="Fixed")
    assert again.code == 0 and [one["id"] for one in versions(root)] == [again.json()["view_id"]]
    assert (root / "replaced" / (first.json()["view_id"] + ".json")).is_file()  # Set aside, not lost.
    assert put(["one"], "--redraft", words="Other", runs=("a", "c")).code == 2  # It would take run b with it.
    monkeypatch.setattr("superevolve.comparison.rated", lambda *_: {"one": "good"})
    assert put(["one"], "--redraft", words="Other").code == 2
    assert read(root, again.json()["view_id"])


def test_an_evaluation_is_handed_over_once_its_questions_and_head_are_there(tmp_path, monkeypatch):
    opened = []
    monkeypatch.setattr(panel, "comparison_link", lambda *_, **__: opened.append(1) or "http://127.0.0.1:1/")
    api = FakeApi()

    def put(what):
        (tmp_path / "f.json").write_text(json.dumps(what))
        return se(["--json", "table", "show", "f.json", "--task", "desk"], home=tmp_path, api=api).json()

    (tmp_path / "t.json").write_text(json.dumps({"title": "Desk", "columns": ["Task", "A", "B"], "case_ids": ["one", "two"], "runs": [{"id": "a"}, ran("b", model="")],
                                                 "rows": [{"original": "Add the bill up", "before": "4", "after": "5"}, {"original": "two", "before": "7", "after": "7"}]}))
    refused = se(["--json", "table", "show", "t.json", "--task", "desk"], home=tmp_path, api=api)
    assert refused.code == 2 and "a: prompt, model, harness; b: model" in refused.err and not versions(tmp_path / ".config/superevolve/comparisons")
    given = json.loads((tmp_path / "t.json").read_text())
    (tmp_path / "t.json").write_text(json.dumps({**given, "runs": [ran("a"), ran("b")]}))
    new = se(["--json", "table", "show", "t.json", "--task", "desk"], home=tmp_path, api=api).json()
    assert new["ready"] is False and not {"url", "open"} & set(new) and not opened
    assert {what: one["count"] for what, one in new["must_fix"].items()} == {"task": 1}
    assert {what: one["count"] for what, one in new["optional"].items()} == {"standard": 2, "criteria": 2, "score": 4}
    made = [{"id": one, "name": one, "about": "x", "make": {"prompt": "none", "model": "M", "harness": "H"}} for one in ("a", "b")]
    (tmp_path / "two.md").write_text("Count the chairs")
    wrong = {"case": "one", "criteria": ["Right"], "before": {"score": 100, "scores": marks(0)}}
    half = put({"runs": [made[0], {**made[1], "make": {"model": "M"}}], "rows": [wrong, {"case": "two", "task": "two.md"}]})
    assert half["must_fix"] == {"make": {"count": 1, "first": ["b"]}, "check": {"count": 1, "first": ["one"]}} and not opened
    bare = put({"runs": made, "rows": [{"case": "two", "after": {"files": [], "score": 80}}]})
    assert bare["must_fix"]["answer"] == {"count": 1, "first": ["two.after"]} and not opened  # Points, and nothing they were given for.
    put({"rows": [{"case": "two", "after": {"files": [], "score": 80, "reply": "Seven"}}]})
    done = put({"runs": made, "rows": [{"case": "one", "because": {"check": "The judge rounds up"}}]})
    assert done["ready"] is True and done["explained"] == 1 and {"url", "open"} & set(done) and len(opened) == 1
    assert done["optional"]["standard"] == {"count": 2, "first": ["one", "two"]}  # Told, and in nobody's way.
    person = se(["table", "show", "--task", "desk"], home=tmp_path, api=api)
    assert person.code == 0 and len(opened) == 2


@pytest.mark.parametrize("reason", [{}, {"make": "x"}, {"check": " "}, "none"])
def test_only_what_contradicts_itself_can_be_explained(tmp_path, reason):
    with pytest.raises(CliError):
        attach_files(tmp_path / "store", table(tmp_path / "store"), {"because": reason}, tmp_path)


def test_what_was_measured_is_shown_with_the_files_and_replaces_none_of_them(tmp_path):
    root, view = tmp_path / "store", table(tmp_path / "store")
    (tmp_path / "fix.sql").write_text("CREATE INDEX a;")
    attach_files(root, view, {"rows": [{"case": "one", "after": {"files": ["fix.sql"], "score": 50, "note": "slow"}, "standard": {"reply": "x"}}]}, tmp_path)
    data = [{"name": "Time", "was": 42.1, "value": 0.35, "unit": "ms"}, {"name": "Pages", "value": 12}]
    attach_files(root, view, {"rows": [{"case": "one", "after": {"data": data}, "standard": {"data": data[1:]}}]}, tmp_path)
    row = json.loads(with_artifacts(root, read(root, view)))["rows"][0]
    assert row["after_output"]["data"] == data and row["standard_output"] == {"files": [], "reply": "x", "data": data[1:]}
    assert [file["name"] for file in row["after_output"]["files"]] == ["fix.sql"] and row["after_output"]["score"] == 50
    for wrong in ([], [{"name": "Time"}], [{"name": "Time", "value": "fast"}], [{"name": "Time", "value": 1, "was": True}], [data[1], data[1]], [{**data[1], "better": "less"}]):
        with pytest.raises(CliError):
            attach_files(root, view, {"rows": [{"case": "one", "after": {"data": wrong}}]}, tmp_path)

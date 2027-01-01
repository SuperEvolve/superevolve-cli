"""One criterion changed from the command line, and a confirmed standard answer put back."""
import io
import json
import threading

import httpx
import pytest

from superevolve import cli
from superevolve.comparison import directory, identity, save, snapshot, versions
from superevolve.comparison_answers import Answers, mark
from superevolve.comparison_criteria import found, rows_of
from superevolve.comparison_tasks import link_task
from superevolve.comparison_workflow import save_workflow
from superevolve.errors import CliError


class SuperEval:
    """Criteria by question and scores by the text they were given on, as the service keeps them."""

    def __init__(self):
        self.held, self.scores, self.judged, self.turn, self.fails, self.saved = {}, {}, [], threading.Lock(), False, None

    def listed(self):
        return [{"question_id": q, "answer_id": a, "state": "done", "score": round(sum(by.values()) / len(by)),
                 "scores": [{"criterion": text, "score": by[text], "reason": "because " + text} for text in self.held[q]]}
                for (q, a), by in self.scores.items() if list(by) == self.held[q]]

    def __call__(self, request):
        if request.url.path == "/v1/tables":
            return httpx.Response(200, json={"tables": [{"benchmark": self.saved}] if self.saved else []})
        path = request.url.path.removeprefix("/v1/criteria").strip("/").split("/")
        body = json.loads(request.content) if request.content else {}
        with self.turn:
            if request.method == "GET" and path == ["scores"]:
                return httpx.Response(200, json={"scores": self.listed()})
            if request.method == "GET" and path == [""]:
                return httpx.Response(200, json={"criteria": [{"question_id": q, "state": "done", "criteria": [{"text": t} for t in texts]} for q, texts in self.held.items()]})
            if request.method == "PATCH":
                texts, was, text = self.held[path[0]], body.get("was"), body.get("text")
                self.held[path[0]] = [*texts, text] if was is None else [text if one == was else one for one in texts if one != was or text]
                return httpx.Response(200, json={"criteria": [{"text": t} for t in self.held[path[0]]]})
            if request.method == "PUT" and len(path) == 3:
                if self.fails:
                    return httpx.Response(402, json={"error": {"code": "insufficient_credits", "message": "no credits"}})
                had = self.scores.get((path[0], path[2]), {})
                new = [t for t in self.held[path[0]] if t not in had]
                self.judged.append((path[1], body["answer"]["text"], new))
                self.scores[path[0], path[2]] = {t: had.get(t, 0 if "砚" in body["answer"]["text"] else 100) for t in self.held[path[0]]}
                return httpx.Response(200, json={"state": "done"})
        return httpx.Response(404, json={"error": {"code": "not_found", "message": path}})


@pytest.fixture
def table(tmp_path, monkeypatch):
    clock = iter(f"2026-01-01T00:00:{n:02d}.000Z" for n in range(60))
    monkeypatch.setattr("superevolve.comparison_answers.now", lambda: next(clock))
    root, service = directory(tmp_path), SuperEval()
    page, _ = snapshot({"columns": ["q", "standard", "actual"], "rows": [{"original": n, "before": "周 " + n, "after": "沈砚 " + n} for n in ("one", "two", "three")]})
    save(root, page)
    link_task(root, page, "names", "Names")
    save_workflow(root, "names", {"source": identity(page), "roles": ["answer", "current"], "columns": ["standard", "actual"], "goal": "real"}, versions(root))
    place = {"eval": "https://eval.test", "key": "secret", "workspace": ""}
    monkeypatch.setattr("superevolve.commands.table.signed_in", lambda context: place)
    for where in ("criteria_edit", "table_cell"):
        monkeypatch.setattr(f"superevolve.commands.{where}.bring_together", lambda *_, **_kw: True)
    monkeypatch.setattr("superevolve.commands.table_cell.sync", lambda *_: True)
    monkeypatch.setattr("superevolve.commands.table_cell.send_opinions", lambda *_: True)
    monkeypatch.setattr("superevolve.commands.criteria_edit.side_panel.open_comparison", lambda *_, **_kw: None)
    sync, later = httpx.Client, httpx.AsyncClient
    monkeypatch.setattr("superevolve.commands.criteria_edit.httpx.Client", lambda **more: sync(transport=httpx.MockTransport(service), **more))

    async def answer(request):
        return service(request)
    monkeypatch.setattr("superevolve.comparison_rubrics.httpx.AsyncClient", lambda **more: later(**{**more, "transport": httpx.MockTransport(answer)}))
    for key in Answers(root, "names").keys:
        service.held[key] = ["像真名", "不重复"]

    def run(*args):
        out, err = io.StringIO(), io.StringIO()
        run.said = err.getvalue
        code = cli.main([*(["table"] if args[0] != "old" else ["benchmark", "criteria"]), *([args[0]] if args[0] != "old" else []), "names", *args[1:], "--json"], home=tmp_path, cwd=tmp_path, environ={"LC_ALL": "en"}, stdout=out, stderr=err)
        return json.loads(out.getvalue()) if code == 0 else err.getvalue() + out.getvalue()
    return root, service, run


def score(root, service):
    from superevolve.comparison_scores import answers
    for side in ("before", "after"):
        for path in answers(root, "names", versions(root)[0]["id"], side):
            service.scores[path.split("/")[0], path.split("/")[-1]] = {"像真名": 90, "不重复": 80}


def test_a_criterion_is_added_to_some_rows_and_only_it_is_judged(table):
    root, service, run = table
    score(root, service)
    told = run("criteria", "--row", "1,3", "--add", " 不用「砚」字 ")
    assert [one["row"] for one in told["rows"]] == [1, 3] and told["scores"] == {"done": 4, "writing": 0, "stalled": 0}
    assert [texts[-1] == "不用「砚」字" for texts in service.held.values()] == [True, False, True]
    assert all(new == ["不用「砚」字"] for _way, _text, new in service.judged) and len(service.judged) == 4
    first = {one["column"]: one for one in told["rows"][0]["scores"]}
    assert first["standard"]["before"] == 85 and first["standard"]["after"] == 90 and first["standard"]["on_it"] == 100
    assert first["actual"]["after"] == 57 and first["actual"]["on_it"] == 0 and first["actual"]["reason"] == "because 不用「砚」字"


def test_a_criterion_is_reworded_or_taken_out_by_number_or_by_its_words(table):
    root, service, run = table
    score(root, service)
    assert run("criteria", "--row", "2")["rows"] == [{"row": 2, "task": "two", "criteria": ["像真名", "不重复"]}] and not service.judged
    told = run("criteria", "--row", "2", "--change", "1", "--to", "像身边的人")
    assert told["rows"][0]["criteria"] == ["像身边的人", "不重复"] and [new for *_, new in service.judged] == [["像身边的人"]] * 2
    assert all(one["criteria"][-1] == "不重复" and len(one["criteria"]) == 1 for one in run("criteria", "--row", "2", "--remove", "身边")["rows"])


def test_nothing_is_scored_that_was_not_scored_before_and_a_failure_is_told(table):
    root, service, run = table
    assert run("criteria", "--row", "all", "--add", "好念")["scores"]["done"] == 0 and not service.judged
    for texts in service.held.values():
        texts.pop()
    score(root, service)
    service.fails = True
    told = run("criteria", "--row", "1", "--add", "好念")
    assert told["scores"]["stalled"] == 2 and told["reason"] == "no credits" and told["rows"][0]["criteria"][-1] == "好念"


def test_a_change_without_rows_is_made_wherever_it_fits_and_scores_what_the_table_shows(table):
    root, service, run = table
    score(root, service)
    service.scores = dict(list(service.scores.items())[:1])  # One scored answer: the table is a scored one.
    told = run("criteria", "--add", "不用「砚」字")
    assert [len(one["scores"]) for one in told["rows"]] == [2, 2, 2] and "before" not in told["rows"][1]["scores"][0]
    service.held[list(service.held)[1]].append("只在这一题")
    assert [one["row"] for one in run("criteria", "--remove", "只在")["rows"]] == [2]


def test_the_table_is_read_in_one_go_and_the_old_names_still_work(table, monkeypatch):
    root, service, run = table
    score(root, service)
    for name in ("bring_together", "sync"):
        monkeypatch.setattr(f"superevolve.commands.table.{name}", lambda *_, **_kw: True)
    monkeypatch.setattr("superevolve.commands.table.side_panel.hand_over", lambda *_, **_kw: None)
    first = run("show")
    assert isinstance(first, dict), first
    rows = first["table"]["rows"]
    assert [one["standard"]["text"] for one in rows] == ["周 one", "周 two", "周 three"] and rows[0]["standard"]["score"] == 85
    assert [(one["column"], one["text"]) for one in rows[1]["actual"]] == [("actual", "沈砚 two")] and rows[2]["criteria"] == ["像真名", "不重复"]
    assert [one["row"] for one in run("show", "--row", "2")["table"]["rows"]] == [2]
    assert [one["row"] for one in run("old", "--row", "2")["rows"]] == [2] and "se table criteria" in run.said()


def test_what_is_not_clear_changes_nothing(table):
    _root, service, run = table
    before = json.dumps(service.held)
    for wrong in (["--remove", "没有"], ["--row", "4", "--add", "x"], ["--row", "x", "--add", "x"], ["--row", "1", "--change", "1"], ["--row", "1", "--to", "x"],
                  ["--row", "1", "--remove", "9"], ["--row", "1", "--remove", "没有"], ["--row", "1", "--add", " "], ["--row", "1", "-m", "m"]):
        assert isinstance(run("criteria", *wrong), str), wrong
    service.held.popitem()
    assert "No criteria yet in rows 3" in run("criteria", "--row", "all", "--add", "x")
    service.held = json.loads(before)
    assert json.dumps(service.held) == before


def test_the_confirmed_answers_are_put_back_in_one_go(table):
    root, _service, run = table
    def text(row):
        answers = Answers(root, "names")
        key = answers.keys[row]
        return answers.found[key][answers.current(key)[0]]["answer"]["text"]
    for row in (0, 1):
        key = Answers(root, "names").keys[row]
        by = {one["answer"]["text"][0]: at for at, one in Answers(root, "names").found[key].items()}
        assert mark(root, "names", key, by["周"], value="good") and mark(root, "names", key, by["沈"], choose=True)
    assert text(0) == "沈砚 one"
    told = run("review", "all", "--use", "approved")
    assert [one["text"] for one in told["rows"]] == ["周 one", "周 two"] and told["without"] == [3] and text(0) == "周 one"
    assert "ever rated good" in run("review", "3", "--use", "approved")
    assert isinstance(run("review", "1,2", "--rate", "good"), str) and isinstance(run("review", "1", "--use", "approved", "--rate", "good"), str)


def test_rows_and_criteria_are_named_as_people_write_them():
    assert rows_of("1,3-5", 6) == [1, 3, 4, 5] and rows_of("all", 2) == [1, 2] and rows_of("2, 2", 2) == [2]
    for wrong in ("0", "7", "", "-1", "2-", "5-3", "1-99999999999"):
        with pytest.raises(CliError):
            rows_of(wrong, 6)
    assert found(["好念", "好念不拗口"], "好念") == "好念" and found(["ab", "abc"], "b") is None and found(["ab"], "0") is None


def test_a_change_says_which_version_of_the_saved_benchmark_has_it(table):
    root, service, run = table
    score(root, service)
    service.saved = {"name": "names", "version": "1.0.1", "state": "current", "left_out": []}
    assert run("criteria", "--row", "1", "--add", "好念")["benchmark"]["version"] == "1.0.1"
    assert "benchmark" not in run("criteria", "--row", "1")

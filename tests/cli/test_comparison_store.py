"""One table on two computers and in the workspace: only what differs travels, and nobody's part is lost."""
import io
import json
import threading
import time

import httpx
from table_service import Workspace

from superevolve import cli, panel
from superevolve.comparison import (
    BLANK,
    directory,
    identity,
    read,
    relate,
    save,
    snapshot,
    versions,
    with_artifacts,
)
from superevolve.comparison_answers import Answers
from superevolve.comparison_check import look
from superevolve.comparison_expected import with_expected
from superevolve.comparison_outputs import attach_files
from superevolve.comparison_ratings import _key, rate, rated, ratings, short
from superevolve.comparison_record import change, record
from superevolve.comparison_store import bring_together, digest, parts, send_opinions
from superevolve.comparison_sync import account, headers, remote
from superevolve.comparison_tasks import link_task, task_views
from superevolve.comparison_workflow import save_workflow
from superevolve.config import Settings

PLACE = {"eval": "https://eval.test", "key": "se_key", "workspace": ""}


def table(root, title="Names", after="right", runs=("r1", "r2")):
    page, _ = snapshot({"title": title, "rows": [{"original": "one", "before": "left", "after": after}], "case_ids": ["a"], "runs": [{"id": r} for r in runs]})
    save(root, page, task="naming")
    link_task(root, page, "naming", "Names")
    return page


def ask(root, service, task="naming"):
    service.calls.clear()
    return bring_together(root, task, PLACE, httpx.MockTransport(service))


def named(root, key, **fields):
    change(root, "naming", lambda kept: kept.setdefault("questions", {}).setdefault(key, {}).update(fields))


def test_a_table_opens_the_same_on_another_computer(tmp_path):
    service, first, second = Workspace(), directory(tmp_path / "a"), directory(tmp_path / "b")
    page = table(first)
    relate(first, page, {"skills": ["naming"], "change": "shorter"})
    named(first, "a", name="First", weight=1.0)
    change(first, "naming", lambda kept: kept.update(plans=[{"id": "p", "saved": 5, "plan": {"source": identity(page)}}], because={"*": "so"}, runs={"r1": {"make": {"model": "M"}, "cells": {"a": {"score": 0.5}}}}))
    assert ask(first, service) and ask(second, service)
    assert parts(first, "naming") == parts(second, "naming") and read(second, identity(page)) == page
    assert record(second, "naming")["plans"] == record(first, "naming")["plans"]
    ours, theirs = versions(first), versions(second)
    assert ours == theirs and theirs[0]["skills"] == ["naming"]
    # Nothing changed: one question, and nothing is read or sent.
    assert ask(first, service) and service.calls == [("GET", [])]
    assert ask(second, service) and service.calls == [("GET", [])]


def test_only_what_changed_travels_and_both_changes_stay(tmp_path):
    service, first, second = Workspace(), directory(tmp_path / "a"), directory(tmp_path / "b")
    table(first)
    named(first, "a", name="First")
    named(first, "b", name="Second")
    ask(first, service), ask(second, service)
    named(second, "a", type="kind")
    assert ask(second, service) and service.calls == [("GET", []), ("PATCH", [("question", "a")])]
    named(first, "a", name="Better")
    assert ask(first, service)
    assert record(first, "naming")["questions"]["a"] == {"name": "Better", "type": "kind"}
    assert ask(second, service) and record(second, "naming")["questions"]["a"] == {"name": "Better", "type": "kind"}


def test_a_question_taken_out_elsewhere_is_out_here_and_is_not_sent_again(tmp_path):
    service, first = Workspace(), directory(tmp_path / "a")
    page = table(first)
    named(first, "a", name="First")
    named(first, "b", name="Second")
    assert rate(first, identity(page), 1, "after", "good")
    assert ask(first, service)
    kept = service.kept["naming"]
    # Somebody takes one out and asks the other differently, so that what was thought of it goes by another name.
    for name in [name for name in kept if name == ("question", "b") or name[0] == "rating"]:
        del kept[name]
    for _ in range(2):
        assert ask(first, service)
        assert ("question", "b") not in kept and not [name for name in kept if name[0] == "rating"]
        assert list(record(first, "naming")["questions"]) == ["a"]
    # Changed here since, it is a change like any other.
    named(first, "a", name="Changed")
    del kept["question", "a"]
    assert ask(first, service) and ("question", "a") in kept


def test_a_change_landing_in_between_is_read_and_put_together(tmp_path):
    service, root = Workspace(), directory(tmp_path)
    table(root)
    named(root, "a", name="First")
    ask(root, service)
    named(root, "a", name="Mine")
    theirs = {"name": "First", "type": "kind"}
    service.between = lambda kept: kept.update({("question", "a"): (digest(theirs), theirs)})
    assert ask(root, service)
    assert service.kept["naming"]["question", "a"][1] == {"name": "Mine", "type": "kind"} == record(root, "naming")["questions"]["a"]


def test_one_process_at_a_time_brings_a_table_together(tmp_path):
    """Two at once put an older question back where the newer was noted as the same, and it was sent as a change: a criterion just added was gone."""
    service, first, second = Workspace(), directory(tmp_path / "a"), directory(tmp_path / "b")
    table(first)
    named(first, "a", name="First")
    ask(first, service), ask(second, service)
    named(second, "a", name="Second")
    ask(second, service)
    who = []

    def slow(request):
        who.append(threading.get_ident())
        time.sleep(0.05)
        return service(request)
    both = [threading.Thread(target=bring_together, args=(first, "naming", PLACE, httpx.MockTransport(slow))) for _ in range(2)]
    [one.start() for one in both], [one.join() for one in both]
    assert len(who) > 2 and len([one for one, before in zip(who, [None, *who], strict=False) if one != before]) == 2
    assert record(first, "naming")["questions"]["a"]["name"] == "Second" == service.kept["naming"]["question", "a"][1]["name"]


def test_a_corrected_page_is_corrected_everywhere_and_a_lost_copy_comes_back(tmp_path):
    from superevolve.comparison import redraft
    service, first, second = Workspace(), directory(tmp_path / "a"), directory(tmp_path / "b")
    old = table(first)
    ask(first, service), ask(second, service)
    fixed, _ = snapshot({"title": "Names", "rows": [{"original": "one", "before": "left", "after": "fixed"}], "case_ids": ["a"], "runs": [{"id": "r1"}, {"id": "r2"}]})
    redraft(first, fixed, "naming", "main")
    save(first, fixed, task="naming")
    link_task(first, fixed, "naming", "Names")
    assert ask(first, service) and ask(second, service)
    assert [v["id"] for v in versions(second)] == [identity(fixed)] and read(second, identity(old)) is None
    (second / (identity(fixed) + ".json")).unlink()
    assert ask(second, service) and read(second, identity(fixed)) == fixed
    assert ("page", identity(fixed)) in service.kept["naming"]


def test_without_an_answer_the_copy_here_stays_and_goes_later(tmp_path):
    service, root = Workspace(), directory(tmp_path)
    page = table(root)
    service.status = 503
    assert ask(root, service) is False
    service.status = 404  # A service that keeps no tables yet.
    assert ask(root, service) is None and read(root, identity(page)) == page
    service.status = 200
    assert ask(root, service) and len(service.kept["naming"]) == 1
    assert bring_together(root, "naming", {}) is False


def test_another_account_starts_afresh(tmp_path):
    service, other, root = Workspace(), Workspace(), directory(tmp_path)
    table(root)
    ask(root, service)
    assert bring_together(root, "naming", {**PLACE, "key": "se_other"}, httpx.MockTransport(other))
    assert other.kept["naming"].keys() == service.kept["naming"].keys()


def test_what_was_not_changed_here_is_no_change_for_another_name_of_the_account(tmp_path):
    """The page of an evaluation named the workspace and the commands did not: each took the older copy for a change, and undid what was changed in the table."""
    service, first, second = Workspace(), directory(tmp_path / "a"), directory(tmp_path / "b")
    table(first)
    named(first, "a", name="First")
    ask(first, service), ask(second, service)
    named(second, "a", name="Second")
    ask(second, service)
    assert bring_together(first, "naming", {**PLACE, "workspace": "ws_1"}, httpx.MockTransport(service))
    assert record(first, "naming")["questions"]["a"]["name"] == "Second" == service.kept["naming"]["question", "a"][1]["name"]


def test_a_page_that_is_not_what_it_says_is_not_kept(tmp_path):
    service, root = Workspace(), directory(tmp_path)
    service.kept["naming"] = {("page", "0" * 64): ("d" * 64, {"page": "{}", "title": "T", "scope": "main"}), ("page", "../x"): ("d" * 64, {"page": "{}", "title": "T", "scope": "main"})}
    assert ask(root, service) and not versions(root) and not (root.parent / "x.json").exists()


def quick(root, service, place=PLACE):
    service.calls.clear()
    with httpx.Client(transport=httpx.MockTransport(service)) as client:
        return send_opinions(root, "naming", place, client)


def test_a_rating_travels_alone_and_the_later_one_stands(tmp_path, monkeypatch):
    clock = iter(f"2026-01-01T00:00:{n:02d}.000Z" for n in range(60))
    monkeypatch.setattr("superevolve.comparison_ratings.now", lambda: next(clock))
    service, first, second = Workspace(), directory(tmp_path / "a"), directory(tmp_path / "b")
    view = identity(table(first))
    ask(first, service), ask(second, service)
    rate(first, view, 1, "before", "good")
    assert quick(first, service)
    [(method, sent)] = service.calls
    assert method == "PATCH" and [kind for kind, _key in sent] == ["rating"]
    assert quick(first, service) and not service.calls  # Nothing is left to send,
    assert ask(first, service) and service.calls == [("GET", [])]  # and the table is the same on both sides.
    assert ask(second, service) and ratings(second, view) == {"1.before": "good"}
    # Both rate it, the second last and before it hears of the first: no request more, and the later one stands everywhere.
    rate(first, view, 1, "before", "fair")
    rate(second, view, 1, "before", None)
    rate(second, view, 1, "after", "bad", "vague")
    assert quick(second, service) and not quick(first, service)
    assert ask(first, service) and ask(second, service)
    assert ratings(first, view) == ratings(second, view) == {"1.after": "bad"}
    assert ask(first, service) and service.calls == [("GET", [])] and ask(second, service) and service.calls == [("GET", [])]


def test_a_rating_made_offline_or_signed_out_goes_later(tmp_path):
    service, root = Workspace(), directory(tmp_path)
    view = identity(table(root))
    rate(root, view, 1, "after", "fair")
    assert not send_opinions(root, "naming", {}, None)
    service.status = 503
    assert not quick(root, service) and ratings(root, view) == {"1.after": "fair"}
    service.status = 200
    assert quick(root, service) and [name[0] for name in service.kept["naming"]] == ["rating"]
    assert ask(root, service) and sorted(name[0] for name in service.kept["naming"]) == ["page", "rating"]


def test_the_page_brings_the_table_together_when_it_opens_and_sends_each_rating(tmp_path):
    service, root, other = Workspace(), directory(tmp_path / "a"), directory(tmp_path / "b")
    page, view = table(root), identity(table(other))
    rate(other, view, 1, "before", "good")
    ask(other, service)
    for place, expected in ((PLACE, True), ({}, False)):
        with panel.Panel({"secret": "local", "comparison": page, "archive": str(root), **place}, httpx.MockTransport(service)) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                own = {"origin": f"http://{server.host}"}
                with httpx.Client(base_url=f"http://{server.host}", trust_env=False) as client:
                    assert client.post(panel.SYNC, json={"id": view}, headers=own).status_code == 403
                    client.get(panel.PAGE, params={"key": "local"})
                    assert client.post(panel.SYNC, json={"id": view, "all": True}, headers=own).json() == {"synced": expected}
                    assert ratings(root, view)["1.before"] == "good"
                    assert client.post(panel.RATINGS, json={"id": view, "row": 1, "side": "after", "value": "good"}, headers=own).status_code == 200
                    service.calls.clear()
                    assert client.post(panel.SYNC, json={"id": view}, headers=own).json() == {"synced": expected}
                    assert [method for method, _names in service.calls] == (["PATCH"] if place else [])
                    assert client.post(panel.SYNC, json={"id": "../config"}, headers=own).json() == {"synced": False}
            finally:
                server.shutdown()


def test_a_table_opens_signed_out_and_says_when_the_workspace_did_not_answer(tmp_path, monkeypatch):
    from superevolve.commands import table as command
    table(directory(tmp_path))
    monkeypatch.setattr(panel, "comparison_link", lambda *a, **kw: "http://127.0.0.1:1234/console/panel.html")
    monkeypatch.setattr(command, "bring_together", lambda *a, **kw: False)

    def asked(**environ):
        out = io.StringIO()
        assert cli.main(["table", "show", "naming", "--json"], home=tmp_path, cwd=tmp_path, environ={"LC_ALL": "en", "SE_TELEMETRY": "0", **environ}, stdout=out) == 0
        return json.loads(out.getvalue())

    assert "workspace_reached" not in asked()
    assert asked(SE_API="https://api.test", SE_KEY="se_key")["workspace_reached"] is False


def test_a_rating_of_what_a_run_left_goes_by_its_files(tmp_path):
    service, roots = Workspace(), [directory(tmp_path / name) for name in "ab"]
    (tmp_path / "a.md").write_text("hello")
    (tmp_path / "b.csv").write_text("x")
    page, _ = snapshot({"title": "Names", "rows": [{"original": "ask", "before": BLANK, "after": BLANK}], "case_ids": ["one"], "runs": [{"id": "A"}, {"id": "B"}]})
    view = identity(page)
    for root in roots:
        save(root, page, task="naming")
        link_task(root, page, "naming", "Names")
        attach_files(root, view, {"rows": [{"case": "one", "before": {"files": [], "reply": "said"}, "after": {"files": ["a.md", "b.csv"]}}]}, tmp_path)
    rate(roots[0], view, 1, "after", "good")
    assert ask(roots[0], service)
    assert [value["reply"] for (kind, _name), (_digest, value) in service.kept["naming"].items() if kind == "rating"] == ["a.md:2cf24dba5fb0a30e b.csv:2d711642b726b044"]
    # The console rates the reply it shows, in a table of its own.
    said = {"original": "ask", "reply": "said", "description": None, "tags": []}
    service.kept["naming"]["rating", _key({"task_id": "naming", **said})] = ("e" * 64, {**said, "value": "bad", "reason": "vague", "rated_at": "2026-12-30T00:00:00.000Z"})
    assert ask(roots[1], service) and ratings(roots[1], view) == {"1.before": "bad", "1.after": "good"}
    assert ask(roots[1], service) and service.calls == [("GET", [])]


def test_the_same_words_with_different_files_are_two_answers(tmp_path):
    root = directory(tmp_path)
    (tmp_path / "a.md").write_text("hello")
    (tmp_path / "b.csv").write_text("x")
    page, _ = snapshot({"title": "Names", "rows": [{"original": "ask", "before": "done", "after": "done"}], "case_ids": ["one"], "runs": [{"id": "A"}, {"id": "B"}]})
    view = identity(page)
    save(root, page, task="naming")
    link_task(root, page, "naming", "Names")
    attach_files(root, view, {"rows": [{"case": "one", "before": {"files": ["a.md"]}, "after": {"files": ["b.csv"]}}]}, tmp_path)
    assert rate(root, view, 1, "before", "bad") == {"1.before": "bad"}
    assert rate(root, view, 1, "after", "good") == {"1.before": "bad", "1.after": "good"}
    # The console names it the same way: rated-table.test.ts has this value.
    assert {one["reply"] for one in rated(root, "naming")} == {"done\na.md:2cf24dba5fb0a30e", "done\nb.csv:2d711642b726b044"}


def test_the_answer_called_good_is_the_expected_one_where_there_is_no_standard(tmp_path):
    root = directory(tmp_path)
    (tmp_path / "a.md").write_text("hello")
    rows = [{"original": "ask", "before": "one", "after": "two"}, {"original": "more", "before": "three", "after": "four"}]
    pages = [snapshot({"title": "Names", "rows": rows, "case_ids": ["x", "y"], "runs": [{"id": left}, {"id": right}]})[0] for left, right in ("AB", "CD")]
    for page in pages:
        save(root, page, task="naming")
        link_task(root, page, "naming", "Names")
    first, second = map(identity, pages)
    attach_files(root, first, {"rows": [{"case": "x", "after": {"files": ["a.md"]}}, {"case": "y", "standard": {"reply": "given"}}]}, tmp_path)

    def shown(view):
        page = with_artifacts(root, read(root, view))
        return [(row.get("kind"), (row.get("standard_output") or {}).get("reply"), row.get("standard_cell")) for row in json.loads(with_expected(root, view, page))["rows"]]
    assert shown(first) == [(None, None, None), (None, "given", None)]
    rate(root, first, 1, "after", "good")
    rate(root, first, 2, "after", "good")  # This question has an answer of its own.
    cell = {"id": first, "row": 1, "side": "after"}
    # It is there whichever runs are compared, with its files.
    files = json.loads(with_expected(root, second, read(root, second)))["rows"][0]["standard_output"]["files"]
    assert [(one["name"], one["url"]) for one in files] == [("a.md", f"/api/comparison/files/{first}/1/after/a.md")]
    assert shown(first) == shown(second) == [("expected", "two", cell), (None, "given", None)]
    assert "standard" not in look(root, first)[0].get("x", [])
    rate(root, first, 1, "before", "good")
    assert shown(first)[0] == ("expected", "one", {**cell, "side": "before"})
    rate(root, first, 1, "before", None)
    assert shown(first)[0][1] == "two"


def test_the_console_and_se_name_a_reply_alike():
    # The same values are in super-evolve/web/src/lib/rated-table.test.ts.
    assert short("\u957f" * 2001) == "\u957f" * 2000 + "\u2026 1b40de65abd93f01"
    asked, reply = "\u95ee", "\u7532"
    assert _key({"task_id": "t-v1", "original": asked + '"\n', "reply": reply, "description": None, "tags": []}) == "1bfa89362a3fa19fb168baa636e0d286cada35b89ba05ca81c401d072667bf8f"
    assert _key({"task_id": "t-v1", "original": asked, "reply": reply, "description": "\u8bf4\u660e", "tags": ["\u4e00", "\u4e8c"]}) == "8fe4e2874fde8a0b849582b4f106d48648d50b360f17dcafd490cbbfee433ddb"


def test_a_command_leaves_a_large_table_for_later_and_sends_the_ratings(tmp_path):
    service, root, other = Workspace(), directory(tmp_path / "a"), directory(tmp_path / "b")
    page = table(root)
    rate(root, identity(page), 1, "before", "good")
    assert bring_together(root, "naming", PLACE, httpx.MockTransport(service), most=10)
    assert {name[0] for name in service.kept["naming"]} == {"rating"}
    rate(root, identity(page), 1, "after", "bad")  # While it is on its way, a rating goes at once.
    assert quick(root, service) and {name[0] for name in service.kept["naming"]} == {"rating"}
    assert ask(root, service)
    assert ask(other, service) and parts(other, "naming") == parts(root, "naming")
    assert ask(root, service) and service.calls == [("GET", [])]
    # A change left for later is still known to be this computer's alone: it is sent as it is, not put together with the old one.
    named(root, "a", name="new " * 100)
    before = json.loads((root / "synced" / "naming.json").read_text())
    assert bring_together(root, "naming", PLACE, httpx.MockTransport(service), most=10)
    assert json.loads((root / "synced" / "naming.json").read_text()) == before
    assert ask(root, service) and [method for method, _names in service.calls] == ["GET", "PATCH"]


def test_a_bad_mark_taken_back_stays_back_when_the_table_is_opened_again(tmp_path):
    """Through the page's own route, then on this computer, on another that had it as bad, and for one kept the older way."""
    service, first, second, late = Workspace(), directory(tmp_path / "a"), directory(tmp_path / "b"), directory(tmp_path / "c")
    page = table(first)
    view = identity(page)
    save_workflow(first, "naming", {"source": view, "roles": ["answer", "current"], "preferences": [], "questions": [], "results": [], "candidates": [], "acceptance": []},
                  task_views(versions(first), "naming"))
    key = Answers(first, "naming").keys[0]

    def standing(root):
        one = Answers(root, "naming").shown()[key]
        return one.get("state"), next(answer.get("rating") for answer in one["history"] if answer["id"] == one["current"])

    def click(root, value, place=PLACE):
        answer = Answers(root, "naming").current(key)[0]
        with panel.Panel({"secret": "local", "comparison": page, "archive": str(root), **place}, httpx.MockTransport(service)) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with httpx.Client(base_url=f"http://{server.host}", trust_env=False) as client:
                    client.get(panel.PAGE, params={"key": "local"})
                    said = client.post(panel.ANSWERS, json={"task": "naming", "question": key, "answer": answer, "action": "rate", "value": value}, headers={"origin": f"http://{server.host}"})
                    assert said.status_code == 200
            finally:
                server.shutdown()

    click(first, "bad")
    # Before ratings were kept by reply, the mark had it too.
    state = json.loads((first / "answers" / "naming.json").read_text())
    [mark] = state["marks"].values()
    mark["rating"] = "bad"
    (first / "answers" / "naming.json").write_text(json.dumps(state))
    assert ask(first, service) and ask(second, service) and ask(late, service)
    assert standing(first) == standing(second) == standing(late) == ("missing", "bad")
    click(first, None)
    assert ask(first, service) and standing(first) == (None, None)
    assert ask(second, service) and standing(second) == (None, None)
    # Taken back with nobody to tell: it holds here, goes the next time, and the older bad one does not come back.
    click(second, "bad"), ask(second, service), ask(first, service)
    assert standing(first) == ("missing", "bad")
    click(first, None, {})
    assert standing(first) == (None, None)
    assert ask(late, service) and standing(late) == ("missing", "bad")
    for root in (first, late, second, first):
        assert ask(root, service) and standing(root) == (None, None)


def test_a_table_made_in_a_hosted_conversation_names_it(tmp_path):
    settings = Settings(tmp_path / "config.json", {}, api="https://eval.test", key="se_key")
    here, hosted = remote(settings, {}), remote(settings, {"SE_SESSION_ID": "sess_1"})
    assert "x-session-id" not in headers(here) and headers(hosted)["x-session-id"] == "sess_1"
    assert account(here) == account(hosted)  # Another conversation is not another account.
    service, root = Workspace(), directory(tmp_path)
    table(root)

    def strict(request):
        return service(request) if request.headers.get("x-session-id") else httpx.Response(403, json={"error": {"code": "forbidden", "message": "a member sandbox must name its hosted session"}})
    told = {}
    assert bring_together(root, "naming", here, httpx.MockTransport(strict), told=told) is False
    assert told == {"workspace_problem": "403 forbidden"}  # The agent can say why, not only that.
    assert bring_together(root, "naming", hosted, httpx.MockTransport(strict)) is True

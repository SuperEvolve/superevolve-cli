"""No table stays on the computer once nobody works on it, and nothing the workspace does not have is taken away."""
import hashlib
import json
import subprocess
import sys

import httpx
import pytest
from se_fake import API, KEY, FakeApi, se
from table_service import Workspace

from superevolve import comparison_store, panel
from superevolve.comparison import directory, identity, save, snapshot
from superevolve.comparison_files import fetch_file, send_files
from superevolve.comparison_outputs import attach_files, find
from superevolve.comparison_ratings import rate, ratings
from superevolve.comparison_store import bring_together, parts
from superevolve.comparison_tasks import link_task
from superevolve.comparison_work import Use, deliver, unsent

PLACE = {"eval": API, "key": KEY, "workspace": ""}
PICTURE = b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 40
SHA = hashlib.sha256(PICTURE).hexdigest()


def table(root, tmp_path, task="work"):
    (tmp_path / "shot.png").write_bytes(PICTURE)
    page, _ = snapshot({"title": "Work", "rows": [{"original": "ask", "before": "one", "after": "two"}], "case_ids": ["a"], "runs": [{"id": "A"}, {"id": "B"}]})
    save(root, page, task=task)
    link_task(root, page, task, "Work")
    attach_files(root, identity(page), {"rows": [{"case": "a", "after": {"files": ["shot.png"]}}]}, tmp_path)
    return identity(page)


def left(root):
    return sorted(str(one.relative_to(root)) for one in root.rglob("*") if one.is_file()) if root.exists() else []


@pytest.fixture
def workspace(monkeypatch):
    monkeypatch.setattr(panel, "send", lambda *_args: False)  # Here and now: the service is in this process.
    service, real = Workspace(), httpx.Client

    def answer(request):
        return service(request) if request.url.path.startswith("/v1/tables") else httpx.Response(404)
    monkeypatch.setattr(httpx, "Client", lambda **given: real(**{**given, "transport": httpx.MockTransport(answer)}))
    return service


@pytest.mark.leaves
def test_a_command_leaves_no_table_and_the_next_one_reads_it_from_the_workspace(tmp_path, workspace):
    root = directory(tmp_path)
    (tmp_path / "shot.png").write_bytes(PICTURE)
    (tmp_path / "names.json").write_text(json.dumps({"title": "Names", "rows": [{"original": "ask", "before": "one", "after": "two"}], "case_ids": ["a"], "runs": [{"id": one, "about": "a run", "make": {"prompt": one, "model": "m", "harness": "h"}} for one in "AB"]}))
    (tmp_path / "files.json").write_text(json.dumps({"rows": [{"case": "a", "after": {"files": ["shot.png"]}}]}))
    assert se(["table", "show", "names.json", "--task", "names", "--json"], home=tmp_path, api=FakeApi()).code == 0
    assert left(root) == []
    added = se(["table", "show", "files.json", "--task", "names", "--json"], home=tmp_path, api=FakeApi())
    assert added.code == 0 and left(root) == [] and workspace.files == {SHA: PICTURE}
    shown = se(["table", "show", "names", "--json"], home=tmp_path, api=FakeApi())
    assert shown.code == 0 and shown.json()["table"]["rows"][0]["after_output"]["files"][0]["name"] == "shot.png" and left(root) == []
    # Without a name it is the one changed last.
    assert se(["table", "show", "--json"], home=tmp_path, api=FakeApi()).json()["task_id"] == "names"


@pytest.mark.leaves
def test_what_the_workspace_did_not_take_stays_until_it_does(tmp_path, workspace):
    root = directory(tmp_path)
    view = table(root, tmp_path)
    workspace.status = 503
    assert Use(root).leave(lambda: PLACE) == ["work"] and (root / (view + ".json")).is_file()
    assert Use(root).leave(dict) == ["work"]  # Signed out.
    workspace.status = 200
    asked = []
    assert Use(root).leave(lambda: PLACE, later=lambda place: not asked.append(place)) == [] and asked == [PLACE] and left(root)  # Another process does.
    deliver(root, PLACE)
    assert left(root) == []
    assert workspace.files == {SHA: PICTURE} and ("page", view) in workspace.kept["work"]
    # A rating given without a line is not lost either.
    bring_together(root, "work", PLACE)
    rate(root, view, 1, "after", "good")
    workspace.status = 503
    assert Use(root).leave(lambda: PLACE) == ["work"] and ratings(root, view) == {"1.after": "good"}
    # Somebody else signed in does not get it unasked.
    workspace.status = 200
    assert Use(root).leave(lambda: {**PLACE, "key": "other"}) == ["work"]
    assert Use(root).leave(lambda: PLACE) == [] and left(root) == []


@pytest.mark.leaves
@pytest.mark.skipif(sys.platform == "win32", reason="the other process is a POSIX one")
def test_the_tables_stay_while_another_process_works_on_them(tmp_path, workspace):
    root = directory(tmp_path)
    table(root, tmp_path)
    bring_together(root, "work", PLACE)
    script = "import sys; from pathlib import Path; from superevolve.comparison_work import Use; use = Use(Path(sys.argv[1])); print('in', flush=True); sys.stdin.read()"
    other = subprocess.Popen([sys.executable, "-c", script, str(root)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        assert other.stdout.readline() == "in\n"
        assert Use(root).leave(lambda: PLACE) == [] and left(root)
    finally:
        other.communicate()
    assert Use(root).leave(lambda: PLACE) == [] and left(root) == []


def test_a_file_cut_off_goes_on_from_what_arrived(tmp_path, workspace, monkeypatch):
    root = directory(tmp_path)
    table(root, tmp_path)
    monkeypatch.setattr("superevolve.comparison_files.PIECE", 4000)
    workspace.arrived[SHA] = PICTURE[:100]
    workspace.piece = 3000
    with httpx.Client() as client:
        send_files(root, parts(root, "work"), "work", PLACE, client, most=10)
        assert workspace.pieces == []  # More than a command waits for.
        send_files(root, parts(root, "work"), "work", PLACE, client)
        assert workspace.files == {SHA: PICTURE} and [at for _sha, at, _size in workspace.pieces] == [100, 3100, 6100, 9100]
        send_files(root, parts(root, "work"), "work", PLACE, client)
    assert len(workspace.pieces) == 4


def test_a_page_reads_a_file_when_it_is_looked_at(tmp_path, workspace):
    here, there = directory(tmp_path / "a"), directory(tmp_path / "b")
    view = table(here, tmp_path)
    assert bring_together(here, "work", PLACE) and bring_together(there, "work", PLACE)
    path = f"{view}/1/after/shot.png"
    assert find(there, path) is None
    with httpx.Client() as client:
        found = find(there, path, lambda sha: fetch_file(there, sha, "work", PLACE, client))
        assert found and found[0].read_bytes() == PICTURE and not unsent(there)
        workspace.files[SHA] = b"something else"
        found[0].unlink()
        assert not fetch_file(there, SHA, "work", PLACE, client) and left(there / "files") == []


@pytest.mark.leaves
def test_a_table_kept_by_an_earlier_version_comes_over_once_and_stays_where_it_was(tmp_path, workspace):
    root = directory(tmp_path)
    before = root.parent / "comparisons"
    view = table(before, tmp_path)
    bring_together(before, "work", PLACE)
    rate(before, view, 1, "after", "good")  # Not sent yet.
    was = left(before)
    assert se(["table", "show", "work", "--json"], home=tmp_path, api=FakeApi()).json()["view_id"] == view
    assert [one["value"] for (kind, _), (_digest, one) in workspace.kept["work"].items() if kind == "rating"] == ["good"] and workspace.files == {SHA: PICTURE}
    assert left(before) == was and left(root) == ["carried/work.json"]
    # What is changed in the workspace afterwards is not undone by it.
    name = next(name for name in workspace.kept["work"] if name[0] == "rating")
    later = {**workspace.kept["work"][name][1], "value": "bad", "rated_at": "2099-01-01T00:00:00.000Z"}
    workspace.kept["work"][name] = (comparison_store.digest(later), later)
    se(["table", "show", "work", "--json"], home=tmp_path, api=FakeApi())
    assert workspace.kept["work"][name][1]["value"] == "bad"


@pytest.mark.leaves
def test_a_page_nobody_looks_at_gives_the_tables_back_and_has_them_again_when_asked(tmp_path, workspace, monkeypatch):
    root = directory(tmp_path)
    view = table(root, tmp_path)
    page = (root / (view + ".json")).read_text()
    with panel.Panel({"secret": "s", "archive": str(root), "comparison": page, **PLACE}, httpx.MockTransport(workspace)) as server:
        server.use = Use(root)
        server.rest()
        assert left(root)  # Somebody looked a moment ago.
        monkeypatch.setattr(panel, "REST_SECONDS", -1)
        server.rest()
        assert left(root) == [] and server.away == ["work"]
        server.wake()
        assert (root / (view + ".json")).is_file() and server.away == []
        assert server.others({"work"}) == [] and server.named[1]
        server.named = (0.0, [])
        assert server.others(set()) == [{"task_id": "work", "title": "Work"}]
        server.use.leave(lambda: PLACE)
        server.use.hold()
        server.open("all")
        assert (root / (view + ".json")).is_file()

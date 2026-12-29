"""A rated table goes to the member's workspace and comes back on another computer; nothing else leaves this one."""
import io
import json
import threading

import httpx

from superevolve import cli, panel
from superevolve.comparison import directory, identity, save, snapshot, versions
from superevolve.comparison_ratings import rate, ratings
from superevolve.comparison_sync import digest, fetch, rated_here, send
from superevolve.comparison_tasks import link_task

PLACE = {"eval": "https://eval.test", "key": "se_key", "workspace": ""}
ROW = {"original": "webnovel", "before": "left", "after": "right", "context": "private note",
       "before_meta": {"description": "about left", "tags": ["one"]}}


class Workspace:
    """The service, as far as a table goes: the later rating of each cell stays."""
    def __init__(self):
        self.kept, self.sent, self.down = {}, [], False

    def __call__(self, request):
        if self.down:
            raise httpx.ConnectError("offline")
        assert request.headers["authorization"] == "Bearer se_key" and request.url.host == "eval.test"
        if request.method == "GET":
            task = request.url.params["task_id"]
            return httpx.Response(200, json={"comparisons": [v for v in self.kept.values() if v["task_id"] == task]})
        body = json.loads(request.content)
        self.sent.append(body)
        key = request.url.path.rsplit("/", 1)[1]
        assert key == digest(body["task_id"], body["content"])
        old = self.kept.get(key, {"ratings": {}})["ratings"]
        merged = {**old, **{c: v for c, v in body["ratings"].items() if c not in old or v["rated_at"] >= old[c]["rated_at"]}}
        self.kept[key] = {**body, "comparison_id": key, "ratings": merged}
        return httpx.Response(200, json=self.kept[key])


def saved(home, rows=(ROW,)):
    root = directory(home)
    page, _ = snapshot({"title": "Names", "rows": list(rows)})
    save(root, page)
    link_task(root, page, "naming", "Names")
    return root, identity(page)


def test_a_rating_goes_on_on_another_computer(tmp_path):
    service = Workspace()
    first, view = saved(tmp_path / "a")
    with httpx.Client(transport=httpx.MockTransport(service)) as client:
        assert not send(first, view, PLACE, client) and not service.sent  # Nobody rated it.
        rate(first, view, 1, "before", "good")
        rated_here(first, view, PLACE)
        assert send(first, view, PLACE, client) and send(first, view, PLACE, client)
        assert len(service.sent) == 1
        assert "private note" not in json.dumps(service.sent)
        second = directory(tmp_path / "b")
        assert fetch(second, "naming", PLACE, httpx.MockTransport(service))
        [there] = versions(second)
        assert there["task_id"] == "naming" and ratings(second, there["id"]) == {"1.before": "good"}
        rate(second, there["id"], 1, "before", None)
        rate(second, there["id"], 1, "after", "bad")
        rated_here(second, there["id"], PLACE)
        assert send(second, there["id"], PLACE, client)
    assert len(service.kept) == 1  # The same table, not a copy.
    assert fetch(first, "naming", PLACE, httpx.MockTransport(service))
    assert ratings(first, view) == {"1.after": "bad"}
    assert len(versions(first)) == 1


def test_a_rating_made_offline_is_sent_later_and_only_to_its_account(tmp_path):
    service = Workspace()
    root, view = saved(tmp_path)
    rate(root, view, 1, "after", "fair")
    rated_here(root, view, PLACE)
    service.down = True
    with httpx.Client(transport=httpx.MockTransport(service)) as client:
        assert not send(root, view, PLACE, client)
        assert ratings(root, view) == {"1.after": "fair"}
        assert not fetch(root, "naming", PLACE, httpx.MockTransport(service))
        service.down = False
        assert not send(root, view, {**PLACE, "key": "another"}, client) and not service.sent
        assert send(root, view, PLACE, client) and len(service.sent) == 1


def test_the_page_says_whether_the_workspace_has_the_table(tmp_path):
    service = Workspace()
    root, view = saved(tmp_path)
    page = (root / (view + ".json")).read_text(encoding="utf-8")
    for place, expected in ((PLACE, True), ({}, False)):
        with panel.Panel({"secret": "local", "comparison": page, "archive": str(root), **place}, httpx.MockTransport(service)) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                own = {"origin": f"http://{server.host}"}
                with httpx.Client(base_url=f"http://{server.host}", trust_env=False) as client:
                    assert client.post(panel.SYNC, json={"id": view}, headers=own).status_code == 403
                    client.get(panel.PAGE, params={"key": "local"})
                    rating = {"id": view, "row": 1, "side": "after", "value": "good"}
                    assert client.post(panel.RATINGS, json=rating, headers=own).status_code == 200
                    assert client.post(panel.SYNC, json={"id": view}, headers=own).json() == {"synced": expected}
                    assert client.post(panel.SYNC, json={"id": "../config"}, headers=own).json() == {"synced": False}
            finally:
                server.shutdown()
        if place:
            (root / "ratings" / "sync" / (view + ".json")).unlink()


def test_comparing_works_signed_out_and_says_when_the_workspace_did_not_answer(tmp_path, monkeypatch):
    from superevolve.commands import compare
    saved(tmp_path)
    monkeypatch.setattr(panel, "comparison_link", lambda *a, **kw: "http://127.0.0.1:1234/console/panel.html")
    monkeypatch.setattr(compare, "fetch", lambda *a: False)

    def asked(**environ):
        out = io.StringIO()
        assert cli.main(["compare", "--task", "naming", "--json"], home=tmp_path, cwd=tmp_path, environ={"LC_ALL": "en", "SE_TELEMETRY": "0", **environ}, stdout=out) == 0
        return json.loads(out.getvalue())

    assert "workspace_reached" not in asked()
    assert asked(SE_API="https://api.test", SE_KEY="se_key")["workspace_reached"] is False

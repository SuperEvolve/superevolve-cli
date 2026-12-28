"""The page of a result on this computer: who may read it, what it passes on, and how an agent is told to show it."""

import json
import threading
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from superevolve import panel, side_panel
from superevolve.config import read_config
from superevolve.errors import CliError

SITE, EVAL, KEY = "https://site.test", "https://eval.test", "sk-live-0123456789abcdef"


@pytest.fixture
def served():
    sent: list[httpx.Request] = []

    def upstream(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        if request.url.path == panel.PAGE:
            return httpx.Response(200, text=f"<meta {panel.MARK}>", headers={"content-type": "text/html"})
        return httpx.Response(200, json={"path": request.url.path})

    server = panel.Panel({"secret": "s3cret", "console": SITE, "eval": EVAL, "key": KEY}, httpx.MockTransport(upstream))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with httpx.Client(base_url=f"http://{server.host}", trust_env=False) as client:
        yield server, client, sent
    server.shutdown()
    server.server_close()


def test_the_secret_of_the_link_opens_the_page_and_its_reads(served):
    server, client, sent = served
    assert server.ready()
    assert client.get(panel.PAGE).status_code == client.get(panel.PAGE, params={"key": "guess"}).status_code == 403
    assert client.get("/api/eval/v1/eval-runs/evr_1").status_code == 403
    page = client.get(panel.PAGE, params={"key": "s3cret", "run": "evr_1"})
    assert page.status_code == 200 and "HttpOnly" in page.headers["set-cookie"] and "SameSite=Strict" in page.headers["set-cookie"]
    sent.clear()
    read = client.get("/api/eval/v1/eval-runs/evr_1/trials/t1/artifacts/verifier/reward.json", headers={"x-workspace-id": "ws_1"})
    assert read.json() == {"path": "/v1/eval-runs/evr_1/trials/t1/artifacts/verifier/reward.json"}
    assert (sent[0].headers["authorization"], sent[0].headers["x-workspace-id"], sent[0].url.host) == (f"Bearer {KEY}", "ws_1", "eval.test")
    assert client.get("/console/assets/a-1.js").status_code == 200
    assert "authorization" not in sent[1].headers  # The key goes to the eval service alone.
    assert client.get("/console/evaluations/evr_1?workspace_id=ws_1").headers["location"] == f"{SITE}/console/evaluations/evr_1?workspace_id=ws_1"
    assert KEY not in page.text


@pytest.mark.parametrize("path", ["/api/eval/v1/benchmarks", "/api/eval/v1/eval-runs/../keys", "/api/eval/v1/eval-runs/a/trials/b/artifacts/%2e%2e/x", "/api/platform/v1/me", "/", "/console/flame"])
def test_it_passes_on_nothing_else(served, path):
    _server, client, sent = served
    client.get(panel.PAGE, params={"key": "s3cret"})
    sent.clear()
    assert client.build_request("GET", path) and client.get(path).status_code == 404 and sent == []


def test_other_sites_and_writes_get_nothing(served):
    _server, client, _sent = served
    client.get(panel.PAGE, params={"key": "s3cret"})
    assert client.get("/api/eval/v1/eval-runs", headers={"host": "evil.test"}).status_code == 403
    assert client.post("/api/eval/v1/eval-runs/evr_1/cancel").status_code == 501


def test_a_site_without_the_page_is_not_served():
    server = panel.Panel({"secret": "s", "console": SITE, "eval": EVAL, "key": KEY}, httpx.MockTransport(lambda _request: httpx.Response(200, text="<title>the console</title>")))
    assert not server.ready()
    server.server_close()


def test_the_state_is_kept_only_in_a_directory_of_this_persons_alone(tmp_path):
    assert panel._writable(tmp_path / "mine")
    (tmp_path / "open").mkdir()
    (tmp_path / "open").chmod(0o755)
    assert not panel._writable(tmp_path / "open")
    (tmp_path / "link").symlink_to(tmp_path / "mine")
    assert not panel._writable(tmp_path / "link")


def test_a_config_kept_from_the_command_is_said_so(tmp_path, monkeypatch):
    def refused(*_args, **_options):
        raise PermissionError(1, "Operation not permitted")

    monkeypatch.setattr(Path, "read_text", refused)
    with pytest.raises(CliError) as caught:
        read_config(tmp_path / "config.json")
    assert caught.value.code == "config_invalid"


def test_an_agent_with_a_terminal_of_its_own_is_still_an_agent(monkeypatch):
    out = SimpleNamespace(stdout=SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr(side_panel.install, "in_sandbox", lambda: False)
    assert side_panel._local(SimpleNamespace(environ={"ANTIGRAVITY_AGENT": "1"}, out=out))
    assert not side_panel._local(SimpleNamespace(environ={}, out=out))
    assert not side_panel._local(SimpleNamespace(environ={"CLAUDECODE": "1", "SE_SESSION_ID": "s"}, out=out))


def test_each_client_is_told_its_own_tool():
    url = "http://127.0.0.1:1/x"
    codex = side_panel.opener({"CODEX_THREAD_ID": "t"}, url)
    assert codex == {"tool": "open_in_codex", "arguments": {"target": {"type": "browser", "url": url}, "placement": "right"}}
    assert side_panel.opener({"CLAUDECODE": "1", "CLAUDE_CODE_ENTRYPOINT": "claude-desktop"}, url) == {"tool": "preview_start", "arguments": {"url": url}}
    assert side_panel.opener({"CLAUDECODE": "1", "CLAUDE_CODE_ENTRYPOINT": "cli"}, url) is None
    assert side_panel.opener({"ANTIGRAVITY_AGENT": "1"}, url) == {"tool": None, "arguments": {"url": url}}
    json.dumps(codex)


def test_the_skills_page_reads_this_computer_and_sends_nothing(served, tmp_path, monkeypatch):
    _server, client, sent = served
    folder = tmp_path / ".agents/skills/pacing"
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text("---\nname: pacing\ndescription: 检查章节节奏\n---\n# 做法\n", encoding="utf-8")
    (tmp_path / ".codex").mkdir()
    (tmp_path / "secret.md").write_text("no", encoding="utf-8")
    monkeypatch.setattr(panel.Path, "home", lambda: tmp_path)
    monkeypatch.delenv("CODEX_HOME", raising=False)
    assert client.get(panel.SKILLS).status_code == client.get(f"{panel.SKILLS}/text", params={"kind": "codex", "name": "pacing"}).status_code == 403
    client.get(panel.PAGE, params={"key": "s3cret"})
    sent.clear()
    agents = {agent["kind"]: agent["skills"] for agent in client.get(panel.SKILLS).json()["agents"]}
    assert [(skill["name"], skill["description"]) for skill in agents["codex"]] == [("pacing", "检查章节节奏")]
    assert "# 做法" in client.get(f"{panel.SKILLS}/text", params={"kind": "codex", "name": "pacing"}).json()["text"]
    assert client.get(f"{panel.SKILLS}/text", params={"kind": "codex", "name": "../../../secret"}).status_code == 404
    assert sent == []


def test_every_link_carries_the_conversation_in_codex_only(monkeypatch, tmp_path):
    monkeypatch.setattr(panel, "_serve", lambda _settings, _environ: "http://127.0.0.1:1/p?key=k")
    monkeypatch.setattr(panel, "_start", lambda *args: "http://127.0.0.1:1/p?key=k")
    assert panel.comparison_link(tmp_path, "", {"CODEX_THREAD_ID": "t1"}, skill="") == "http://127.0.0.1:1/p?key=k&skills=1&thread=t1"
    assert panel.comparison_link(tmp_path, "", {"CLAUDECODE": "1"}, skill="") == "http://127.0.0.1:1/p?key=k&skills=1"
    assert panel.link(None, "evr_1", "ws_1", {"CODEX_THREAD_ID": "t1"}).endswith("&run=evr_1&workspace_id=ws_1&thread=t1")
    assert panel.link(None, "evr_1", "ws_1", {"CLAUDECODE": "1"}).endswith("&run=evr_1&workspace_id=ws_1")
    assert panel.draft_link(None, tmp_path, {"CODEX_THREAD_ID": "t1"}).endswith("&thread=t1")
    assert "thread" not in panel.draft_link(None, tmp_path, {"CLAUDECODE": "1"})

"""The connector and evaluation commands are independent."""
import asyncio
import base64
import json
import platform

import httpx
import pytest
from se_fake import FakeApi, eval_run, se
from websockets.asyncio.server import serve

from superevolve import __version__
from superevolve.bridge import connect_model, forward


@pytest.mark.parametrize("url", [
    "https://someone:secret@example.org", "http://example.org/v1", "https://example.org/v1?key=test",
    "http://127.0.0.1:1234/v1#fragment",
])
def test_endpoint_and_key_are_local_only(tmp_path, url):
    api = FakeApi()
    refused = se(["bridge", "start", "--model", "my-model", "--base-url", url, "--json"], home=tmp_path, api=api)
    assert refused.code == 2 and "secret" not in refused.err and not api.sent


def test_only_the_model_reference_reaches_the_platform(tmp_path):
    api = FakeApi({"POST /v1/eval-runs": eval_run()})
    result = se(["eval", "run", "bench", "-s", "train", "--model-source", "own", "--model", "team/qwen:8b", "--agent", "support@v2",
                 "--no-wait", "--json"], home=tmp_path, api=api)
    assert result.code == 0, result.err
    body, = api.bodies("POST", "/v1/eval-runs")
    assert body["agent"] == {"name": "opencode", "model": "bridge/team/qwen:8b"}
    assert (body["type"], body["concurrency"], body["harness"]) == ("agent", 1, "support@v2")
    assert len(api.sent) == 1


@pytest.mark.parametrize("filename,content", [
    ("auth.json", '{"key":"sensitive"}'), (".env", "KEY=sensitive"),
    ("opencode.jsonc", '{"provider":{"a":{"options":{"apiKey":"sensitive"}}}}'),
    ("opencode.json", '{"provider":{"a":{"options":{"baseURL":"sensitive"}}}}'),
])
def test_bridge_rejects_private_provider_configuration_before_upload(tmp_path, filename, content):
    folder = tmp_path / "harness"
    folder.mkdir()
    (folder / filename).write_text(content)
    api = FakeApi()
    result = se(["eval", "run", "bench", "--model-source", "own", "--model", "test", "--agent", str(folder), "--no-wait", "--json"], home=tmp_path, api=api)
    assert result.code == 2 and not api.sent
    assert "sensitive" not in result.err


@pytest.mark.asyncio
async def test_real_path_only_preserves_tools_and_stream_and_never_relays_response_headers():
    body = {"messages": [{"role": "user", "content": "test"}], "model": "trial/wrong", "tools": [{"type": "function"}], "stream": True}
    data = b'data: {"choices":[]}\n\ndata: [DONE]\n\n'
    frames = []

    def provider(req):
        assert str(req.url) == "http://localhost:11434/v1/chat/completions"
        assert json.loads(req.content) == {**body, "model": "qwen:8b"}
        assert req.headers["authorization"] == "Bearer my-secret"
        assert "cookie" not in req.headers and "x-harbor" not in req.headers
        return httpx.Response(200, content=data, headers={"content-type": "text/event-stream", "set-cookie": "private=true"})

    async def send(frame):
        frames.append(json.loads(frame))

    async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
        await forward(client, {"base_url": "http://localhost:11434/v1", "provider_key": "my-secret", "model": "qwen:8b"},
                      {"request_id": "one", "body_b64": base64.b64encode(json.dumps(body).encode()).decode(),
                       "target": "https://unused.invalid/", "headers": {"cookie": "a", "x-harbor": "b"}}, send, asyncio.Semaphore(1))
    assert [f["type"] for f in frames] == ["response_start", "response_chunk", "response_end"]
    assert base64.b64decode(frames[1]["body_b64"]) == data
    assert "my-secret" not in str(frames) and "private" not in str(frames)


@pytest.mark.asyncio
async def test_reconnect_pins_original_workspace_and_waits_for_server_to_expire_previous_socket(monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    requests = []
    states = []

    agents = set()

    def handshake(connection, request):
        requests.append(request.headers.get("X-Workspace-Id"))
        agents.add(request.headers["User-Agent"])
        if len(requests) == 2:
            return connection.respond(409, "the previous connection is still expiring")
        return None

    async def connected(socket):
        await socket.send(json.dumps({"type": "ready", "model": "local", "workspace_id": "ws_lab", "web": False}))
        if len(requests) == 1:
            await socket.close(1001)
        else:
            await socket.close(1008, "credential revoked")

    async with serve(connected, "127.0.0.1", 0, process_request=handshake) as server:
        port = server.sockets[0].getsockname()[1]
        config = {"api": f"http://127.0.0.1:{port}", "model": "local", "credential": "test", "concurrency": 1}
        await asyncio.wait_for(connect_model(config, lambda state, **fields: states.append((state, fields))), 12)
    assert requests == [None, "ws_lab", "ws_lab"]
    assert agents == {f"se/{__version__} ({platform.system()} {platform.machine()})"}
    assert [state for state, _ in states] == ["online", "reconnecting", "reconnecting", "online", "failed"]
    assert states[-1][1]["error"] == "bridge_rejected"

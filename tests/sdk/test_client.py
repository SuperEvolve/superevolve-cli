import asyncio
import json
import os
import socket
import threading

import httpx
import pytest

from fakes import Fake, error
from superevolve_sdk import SDK_VERSION, ApiConnectionError, ApiError, Client, ConfigError, Retry, models


def run(coroutine):
    return asyncio.run(coroutine)


def test_each_path_goes_to_its_service():
    fake = Fake(lambda request, _: httpx.Response(200, json={}))
    client = fake.client(base_url="https://api.test/", services={"eval": "http://eval-api:8080/", "sessions": "http://harness:8080"})

    async def calls():
        await client.get("/v1/accounts/current")
        await client.get("/v1/eval-runs/{run_id}", path={"run_id": "run/1 x"})
        await client.get("/v1/sessions")
        await client.get("/v1/eval-runs", query={"limit": 5, "after": None})

    run(calls())
    assert [str(request.url) for request in fake.sent] == [
        "https://api.test/v1/accounts/current", "http://eval-api:8080/v1/eval-runs/run%2F1%20x", "http://harness:8080/v1/sessions",
        "http://eval-api:8080/v1/eval-runs?limit=5",
    ]
    with pytest.raises(ConfigError, match="no address for molt, autobench, sessions"):
        Client(services={"platform": "http://p", "eval": "http://e"})
    with pytest.raises(ValueError, match="needs its run_id"):
        client.url("/v1/eval-runs/{run_id}")


def test_who_calls_and_the_key():
    fake = Fake(lambda request, _: httpx.Response(200, json={}))
    run(fake.client().get("/v1/accounts/current"))
    run(fake.client(api_key="sk-test", client="molt/abc123").get("/v1/accounts/current"))
    assert [(r.headers.get("x-se-client"), r.headers.get("authorization")) for r in fake.sent] == [
        (f"superevolve-py/{SDK_VERSION}", None), ("molt/abc123", "Bearer sk-test"),
    ]


def test_the_session_it_works_in_goes_with_every_request():
    fake = Fake(lambda request, _: httpx.Response(202, json={}))
    session = "sess_" + "ab" * 16
    run(fake.client(api_key="sk-sandbox", session_id=session).post("/v1/eval-runs", json={}))
    run(fake.client(api_key="sk-sandbox").post("/v1/eval-runs", json={}))
    assert [request.headers.get("x-session-id") for request in fake.sent] == [session, None]


def test_a_keyed_create_keeps_its_key_across_tries_and_an_unkeyed_one_is_sent_once():
    fake = Fake(lambda request, index: error(503, "eval_unavailable") if index == 0 else httpx.Response(201, json={"ok": True}))
    run(fake.client().post("/v1/eval-runs", json={"benchmark": "b"}))
    assert len(fake.sent) == 2
    assert len(fake.sent[0].headers["idempotency-key"]) == 36
    assert fake.sent[1].headers["idempotency-key"] == fake.sent[0].headers["idempotency-key"]
    assert json.loads(fake.sent[1].content) == {"benchmark": "b"}

    once = Fake(lambda request, _: error(503, "engine_unavailable"))
    with pytest.raises(ApiError) as raised:
        run(once.client().post("/v1/workspaces", json={"name": "Support"}))
    assert (raised.value.code, raised.value.retryable, len(once.sent), once.sent[0].headers.get("idempotency-key")) == ("engine_unavailable", True, 1, None)


def test_a_read_is_tried_again_when_nothing_answers_never_on_a_refusal():
    def flaky(request, index):
        if index == 0:
            raise httpx.ConnectError("refused")
        return error(503, "database_unavailable") if index == 1 else httpx.Response(200, json={"eval_runs": []})

    fake = Fake(flaky)
    assert run(fake.client().get("/v1/eval-runs")) == {"eval_runs": []}
    assert len(fake.sent) == 3

    def down(request, index):
        raise httpx.ConnectError("refused")

    gone = Fake(down)
    with pytest.raises(ApiConnectionError) as raised:
        run(gone.client().get("/v1/eval-runs"))
    assert isinstance(raised.value.__cause__, httpx.ConnectError) and len(gone.sent) == 3

    refused = Fake(lambda request, _: error(404, "not_found"))
    with pytest.raises(ApiError):
        run(refused.client().get("/v1/eval-runs/{run_id}", path={"run_id": "x"}))
    assert len(refused.sent) == 1


def test_a_success_whose_answer_is_off_the_contract_is_the_services_fault():
    # A field the model requires is missing, or the body is not JSON at all: one code for both.
    for answer in (httpx.Response(200, json={"scenarios": [{"id": "sc_1"}]}), httpx.Response(200, text="<html>proxy</html>")):
        fake = Fake(lambda request, _, answer=answer: answer)
        with pytest.raises(ApiError) as raised:
            run(fake.client().get("/v1/scenarios", engine="molt", model=models.ListScenariosResponse200))
        assert (raised.value.code, raised.value.status, len(fake.sent)) == ("invalid_response", 502, 1)


def test_a_401_is_passed_on_and_raised_never_tried_again():
    seen = []
    fake = Fake(lambda request, _: error(401, "unauthenticated"))
    with pytest.raises(ApiError) as raised:
        run(fake.client(on_unauthenticated=seen.append).get("/v1/accounts/current"))
    assert (raised.value.status, len(fake.sent), [e.code for e in seen]) == (401, 1, ["unauthenticated"])


def test_a_cancelled_request_is_not_tried_again():
    async def cancelled():
        fake = Fake(lambda request, _: error(503, "database_unavailable"))
        client = fake.client(retry=__import__("superevolve_sdk").Retry(attempts=5, delay=60))
        task = asyncio.create_task(client.get("/v1/eval-runs"))
        await asyncio.sleep(0.05)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        return len(fake.sent)

    assert run(cancelled()) == 1


def test_an_error_is_data_and_an_answer_parses_into_its_model():
    def answer(request, _):
        if "scenarios" in request.url.path:
            return httpx.Response(422, json={"detail": "no such scenario"}, headers={"x-request-id": "req_engine"})
        if "uploads" in request.url.path:
            return httpx.Response(200, json={"state": "a_state_added_later", "brand_new": 1})
        return error(409, "no_active_account", "req_9")

    client = Fake(answer).client()
    with pytest.raises(ApiError) as account:
        run(client.get("/v1/accounts/current"))
    assert (account.value.status, account.value.code, str(account.value), account.value.request_id, account.value.retryable) == (
        409, "no_active_account", "no_active_account happened", "req_9", False)
    with pytest.raises(ApiError) as engine:
        run(client.get("/v1/scenarios/{scenario_id}", path={"scenario_id": "s"}))
    assert (engine.value.status, engine.value.code, engine.value.request_id, engine.value.body) == (422, None, "req_engine", {"detail": "no such scenario"})
    upload = run(client.get("/v1/datasets/uploads/{upload_id}", path={"upload_id": "u"}, model=models.DatasetUpload))
    assert (upload.state, upload.additional_properties, upload.upload_id is models.UNSET) == ("a_state_added_later", {"brand_new": 1}, True)


def test_a_socks_proxy_from_the_environment_is_used_and_its_cut_reply_is_no_answer(monkeypatch):
    # ALL_PROXY=socks5://... (how many developers reach the internet) needs socksio, which the SDK
    # depends on through httpx[socks]: the request goes to the proxy rather than failing to start.
    # This proxy closes after the greeting, which httpcore passes on as socksio's own error.
    for name in [name for name in os.environ if name.lower().endswith("_proxy")]:
        monkeypatch.delenv(name)
    greetings = []
    with socket.create_server(("127.0.0.1", 0)) as proxy:
        proxy.settimeout(5)  # A client that never comes fails the test rather than hanging it.

        def accept_once():
            connection, _ = proxy.accept()
            with connection:
                greetings.append(connection.recv(3))

        listener = threading.Thread(target=accept_once)
        listener.start()
        monkeypatch.setenv("ALL_PROXY", f"socks5://127.0.0.1:{proxy.getsockname()[1]}")

        async def call():
            async with Client(base_url="https://api.test", retry=Retry(attempts=1)) as client:
                await client.get("/v1/accounts/current")

        with pytest.raises(ApiConnectionError):
            run(call())
        listener.join()
    assert greetings == [b"\x05\x01\x00"]  # SOCKS 5, one method offered: no authentication.

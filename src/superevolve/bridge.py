"""Local OpenAI-compatible inference. No provider credential or address leaves this process."""
from __future__ import annotations

import asyncio
import base64
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlencode, urlsplit, urlunsplit

import httpx
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidHandshake, InvalidStatus

from superevolve import CLIENT
from superevolve_sdk.client import user_agent


async def forward(client: httpx.AsyncClient, config: dict, frame: dict, send, limit: asyncio.Semaphore):
    async def respond(kind: str, **fields):
        await send(json.dumps({"type": kind, "request_id": frame["request_id"], **fields}))

    try:
        body = json.loads(base64.b64decode(frame["body_b64"], validate=True))
        if not isinstance(body, dict) or not isinstance(body.get("messages"), list):
            raise TypeError("invalid request")
        body["model"] = config["model"]
        headers = {"accept-encoding": "identity"}
        if config.get("provider_key"):
            headers["authorization"] = "Bearer " + config["provider_key"]
        # No forwarded URL, headers, cookies or redirects. Keep stream, messages and tool definitions intact.
        request = httpx.Request("POST", config["base_url"] + "/chat/completions", json=body, headers=headers)
        async with limit:
            response = await client.send(request, stream=True)
            try:
                if not response.is_success:
                    await respond("error", code="upstream_error")
                    return
                mime = response.headers.get("content-type", "").split(";")[0].strip().lower()
                if mime not in ("text/event-stream", "application/json"):
                    await respond("error", code="upstream_error")
                    return
                await respond("response_start", content_type=mime)
                async for chunk in response.aiter_bytes():
                    for i in range(0, len(chunk), 65536):
                        await respond("response_chunk", body_b64=base64.b64encode(chunk[i:i + 65536]).decode("ascii"))
                await respond("response_end")
            finally:
                await response.aclose()
    except httpx.TimeoutException:
        await respond("error", code="upstream_timeout")
    except httpx.HTTPError:
        await respond("error", code="upstream_error")
    except (ValueError, TypeError, KeyError, UnicodeError):
        await respond("error", code="invalid_request")


async def serve(socket, config: dict, notify) -> None:
    welcome = json.loads(await asyncio.wait_for(socket.recv(), timeout=10))
    if welcome.get("type") != "ready" or welcome.get("model") != config["model"]:
        raise ValueError("invalid bridge handshake")
    if config.get("workspace") and config["workspace"] != welcome["workspace_id"]:
        raise ValueError("wrong workspace")
    config["workspace"] = welcome["workspace_id"]
    notify("online", workspace_id=config["workspace"], web=welcome["web"])
    active: dict[str, asyncio.Task] = {}
    limit = asyncio.Semaphore(config["concurrency"])
    async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=httpx.Timeout(None, connect=15)) as client:
        async def dispatch(frame):
            try:
                await forward(client, config, frame, socket.send, limit)
            except ConnectionClosed:
                return
            except Exception:
                await socket.close(1011, "local_model_error")
                raise
            finally:
                active.pop(frame["request_id"], None)

        try:
            async for raw in socket:
                frame = json.loads(raw)
                key = frame["request_id"]
                if frame["type"] == "cancel":
                    if task := active.get(key):
                        task.cancel()
                elif frame["type"] == "request" and key not in active and len(active) < 256:
                    active[key] = asyncio.create_task(dispatch(frame))
                else:
                    raise ValueError("invalid bridge frame")
        finally:
            pending = list(active.values())
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)


class BridgeConnection(connect):
    # The account and member credentials are for the configured platform only.
    def process_redirect(self, exc: Exception) -> Exception:
        return exc


async def connect_model(config: dict, notify):
    api = urlsplit(config["api"])
    url = urlunsplit(("wss" if api.scheme == "https" else "ws", api.netloc,
                      api.path.rstrip("/") + "/v1/models/bridges/connect", urlencode({"model": config["model"]}), ""))
    headers = {"Authorization": "Bearer " + config["credential"]}
    if config.get("member_key"):
        headers["X-SE-Bridge-Member"] = config["member_key"]
    wait = 1
    online_once = False

    def ready(state, **info):
        nonlocal online_once
        online_once = True
        notify(state, **info)

    while True:
        if config.get("workspace"):
            headers["X-Workspace-Id"] = config["workspace"]
        cause = "connection_closed"
        try:
            async with BridgeConnection(url, additional_headers=headers, user_agent_header=user_agent(CLIENT), max_size=32 << 20,
                               compression=None, open_timeout=12, close_timeout=2, ping_interval=15) as socket:
                wait = 1
                await serve(socket, config, ready)
        except InvalidStatus as exc:
            code = exc.response.status_code
            cause = f"http_{code}"
            # After a broken link the server may still be waiting for a heartbeat
            # from the old socket. A first registration conflict is a real duplicate.
            if 300 <= code < 500 and code != 429 and not (code == 409 and online_once):
                notify("failed", error={401: "bridge_unauthenticated", 403: "bridge_forbidden",
                                        409: "bridge_already_connected"}.get(code, "bridge_rejected"))
                return
        except ConnectionClosed as exc:
            if exc.rcvd and exc.rcvd.code in (1002, 1008, 1009):
                notify("failed", error="bridge_rejected")
                return
        except (OSError, TimeoutError, InvalidHandshake) as error:
            cause = type(error).__name__
        notify("reconnecting", cause=cause)
        await asyncio.sleep(wait)
        wait = min(15, wait * 2)


async def worker(config: dict) -> None:
    root = Path(config.pop("directory"))
    state = root / "status.json"
    record = {"model": config["model"], "pid": os.getpid(), "state": "starting"}

    def notify(status, **fields):
        if status == "online":
            record.pop("cause", None)
        record.update(fields, state=status)
        part = root / "status.tmp"
        part.write_text(json.dumps(record), encoding="utf-8")
        part.replace(state)

    notify("starting")
    connection = asyncio.create_task(connect_model(config, notify))
    try:
        while not connection.done() and not (root / "stop").exists():
            await asyncio.sleep(0.25)
        if connection.done():
            await connection
        else:
            connection.cancel()
            await asyncio.gather(connection, return_exceptions=True)
            notify("stopped")
    except Exception as exc:
        notify("failed", error="bridge_worker_failed", cause=type(exc).__name__)
        raise


if __name__ == "__main__":
    asyncio.run(worker(json.load(sys.stdin)))

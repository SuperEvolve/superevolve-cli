"""The platform's models for an agent of this computer, at an address of this computer that lives as long as a run.
The agent gets a token of that run; the account's key stays in this process."""
from __future__ import annotations

import contextlib
import json
import secrets
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, urlunsplit

import httpx

CHAT = "/v1/chat/completions"
MESSAGES, RESPONSES = "/v1/messages", "/v1/responses"
# What the agents speak: Claude Code the first two, Codex the last. The platform takes each of them for every model.
PATHS = {MESSAGES, "/v1/messages/count_tokens", CHAT, RESPONSES}


def address_of(api: str) -> str:
    """Where a site takes model calls: beside its API, `model` for `platform` in the host's first label."""
    parts = urlsplit(api)
    first, dot, rest = parts.netloc.partition(".")
    return urlunsplit((parts.scheme, first.replace("platform", "model") + dot + rest, "", "", ""))


def refused(address: str, key: str, model: str, path: str, transport: httpx.BaseTransport | None = None) -> str:
    """Why the model takes no calls the way this agent makes them, or nothing. An agent tries again for minutes before it says so."""
    asked = {"input": "hi", "max_output_tokens": 16} if path == RESPONSES else {"messages": [{"role": "user", "content": "hi"}], "max_tokens": 16}
    said = ""
    with httpx.Client(timeout=60, transport=transport) as client:
        for wait in (2, 0):
            try:
                answer = client.post(address + path, json={"model": model, **asked}, headers={"authorization": f"Bearer {key}"})
            except httpx.HTTPError as error:
                said = type(error).__name__
            else:
                if answer.status_code < 400 or answer.status_code == 400:  # A model may want more than so short a question gives.
                    return ""
                with contextlib.suppress(ValueError, KeyError, TypeError):
                    said = str(answer.json()["error"]["message"])
                said = f"{answer.status_code} {said}".strip()
                if answer.status_code < 500 and answer.status_code != 429:
                    break
            time.sleep(wait)
    return said


@contextlib.contextmanager
def lent(address: str, key: str, model: str, transport: httpx.BaseTransport | None = None) -> Iterator[tuple[str, str]]:
    """The address and the token to call `model` with, and no other."""
    token = secrets.token_urlsafe(24)
    client = httpx.Client(timeout=httpx.Timeout(900, connect=30), transport=transport)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_said: object) -> None:
            pass

        def refuse(self, status: int, said: str) -> None:
            body = json.dumps({"error": {"message": said}}).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            given = self.headers.get("x-api-key") or self.headers.get("authorization", "").removeprefix("Bearer ")
            if not secrets.compare_digest(given.encode(), token.encode()):
                return self.refuse(401, "not this run's token")
            path = urlsplit(self.path).path
            if path not in PATHS:
                return self.refuse(404, "only POST " + ", ".join(sorted(PATHS)))
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)))
                body["model"] = model
            except (ValueError, TypeError):
                return self.refuse(400, "not a JSON object")
            started, told = False, {name: value for name in ("anthropic-version", "anthropic-beta") if (value := self.headers.get(name))}
            try:
                with client.stream("POST", address + path, json=body, headers={**told, "authorization": f"Bearer {key}", "accept-encoding": "identity"}) as answer:
                    self.send_response(answer.status_code)
                    self.send_header("content-type", answer.headers.get("content-type", "application/json"))
                    self.end_headers()  # HTTP/1.0: the answer ends where the connection does.
                    started = True
                    for chunk in answer.iter_bytes():
                        self.wfile.write(chunk)
                        self.wfile.flush()
            except httpx.HTTPError as error:
                if not started:
                    self.refuse(502, type(error).__name__)
            except OSError:  # The agent hung up.
                pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", token
    finally:
        server.shutdown()
        server.server_close()
        client.close()

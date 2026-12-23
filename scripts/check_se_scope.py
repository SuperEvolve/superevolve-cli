"""Adversarial skill delivery tests. All service traffic stays on loopback."""
import json
import os
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.server.hits += 1
        assert self.path == "/v1/local-agents"
        self.send_response(self.server.code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(self.server.payload).encode())


def agent(kind, host, mine, *skills):
    return {"kind": kind, "machine": {"name": host}, "mine": mine, "skills": [
        {"name": name, "scope": scope, "description": "中文 / EN"} for name, scope in skills]}


def cases():
    user = ("summary", "user")
    project = ("summary", "project")
    a = agent("codex", "工作站", True, user, project)
    b = agent("codex", "laptop", True, ("reports:summary", "user"))
    c = agent("cursor", "工作站", True)
    other = agent("codex", "工作站", False, ("external", "user"))
    yield "owner", [other, a], [], [a]
    yield "two-devices", [a, b], [], [a, b]
    yield "empty", [c], [], [c]
    yield "team", [other, a], ["--all"], [other, a]
    yield "missing", [a, b], ["--kind", "trae"], []
    yield "no-agents", [], [], []
    yield "unknown-owner", [{k: v for k, v in other.items() if k != "mine"}], [], []
    for kind in ("claude-code", "cursor", "codex", "trae", "workbuddy", "antigravity", "dsh"):
        chosen = agent(kind, "demo", True, ("品牌:标题", "project"))
        distractor = c if kind == "codex" else a
        yield kind, [other, distractor, chosen], ["--kind", kind], [chosen]
    yield "unauthorized", None, [], None
    yield "malformed", {}, [], None


def run(root, tmp, api):
    env = {k: v for k, v in os.environ.items() if not k.startswith("SE_")}
    env.update(SE_API=f"http://127.0.0.1:{api.server_port}", HOME=str(tmp),
               SE_KEY=secrets.token_hex(), UV_CACHE_DIR=str(Path.home()/".cache/uv"))
    errors = []
    start = time.monotonic()
    for n, (label, rows, flags, expected) in enumerate(cases(), 1):
        api.hits = 0
        api.code = 401 if rows is None else 200
        api.payload = {"agents": rows} if isinstance(rows, list) else rows
        dest = tmp / "技能 report.json"
        dest.write_text("previous")
        result = subprocess.run([root/"bin/se", "agent", "skills", *flags, "-o", dest, "--json"],
                                env=env, capture_output=True, timeout=25)
        if expected is None:
            ok = result.returncode != 0 and dest.read_text() == "previous"
        else:
            ok = result.returncode == 0 and json.loads(dest.read_text()) == {"agents": expected} and not dest.stat().st_mode & 0o077
        if not ok or api.hits != 1:
            errors.append((label, api.hits, result.returncode))
    print(dict(count=n, errors=errors, elapsed=round(time.monotonic()-start, 2)))
    return bool(errors)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, HTTPServer(("127.0.0.1", 0), Handler) as api:
        threading.Thread(target=api.serve_forever, daemon=True).start()
        sys.exit(run(Path(sys.argv[1]).resolve(), Path(tmp), api))

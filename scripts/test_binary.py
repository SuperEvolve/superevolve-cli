"""Exercise a released plugin with an empty PATH and loopback-only service fixtures."""
import json
import os
import plistlib
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from websockets.sync.server import serve


class Endpoint(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_PUT(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        data = {"machine_id": self.path.split("/")[-1], "name": body["name"], "workspace_id": "ws_test",
                "agents": [agent["kind"] for agent in body["agents"]], "heartbeat_seconds": 1, "offline_after_seconds": 90}
        encoded = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(encoded)
        self.server.reports.append(body)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(204)
        self.end_headers()
        self.server.commands.extend(body["commands"])

    def do_DELETE(self):
        self.send_response(204)
        self.end_headers()


def bridge(socket):
    socket.send(json.dumps({"type": "ready", "model": "demo", "workspace_id": "ws_test", "web": False}))
    for _ in socket:
        pass


def wait_until(check):
    for _ in range(120):
        if check():
            return
        time.sleep(.1)
    raise AssertionError("worker did not reach the expected state")


def smoke(program, home, server, websocket):
    env = {"SE_AUTO_UPDATE": "0", **{k: os.environ[k] for k in ("SYSTEMROOT", "TEMP", "TMP", "TMPDIR") if k in os.environ}}
    env.update(HOME=str(home), USERPROFILE=str(home), PATH="", LC_ALL="zh_CN.UTF-8")
    def run(*args):
        result = subprocess.run([program, *args, "--json"], cwd=home, env=env, capture_output=True, check=False, timeout=30)
        if result.returncode:
            raise RuntimeError((args[:2], result.returncode, result.stderr.decode(errors="replace")[:240]))
        return json.loads(result.stdout)

    out = run("benchmark", "author", "start", "--title", "退款", "--driver", "codex", "--requirements",
              "中文全量回归，不切分", "--dry-run", "--sample-dir", "example")
    assert out["language"] == "zh" and "整数" in (home / "example/instruction.md").read_text(encoding="utf-8")
    config = home / ".config/superevolve"
    config.mkdir(parents=True, exist_ok=True)
    settings = {"api": f"http://127.0.0.1:{server.server_port}", "key": secrets.token_hex(20)}
    path = config / "config.json"
    path.write_text(json.dumps(settings))
    path.chmod(0o600)
    skill = home / ".claude/skills/refund"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: refund\ndescription: demo\n---\n")
    root = config / "agents"
    resumed = None
    try:
        receipt = run("agent", "connect", "--name", "local")
        assert receipt["autostart"] and run("agent", "status")["connected"]
        assert any(s["name"] == "refund" for a in server.reports[0]["agents"] for s in a["skills"])
        wait_until(lambda: len(server.reports) >= 2)
        wait_until(lambda: any(sent["command"] == "agent connect" for sent in server.commands))
        assert not run("telemetry", "off")["enabled"]
        command = [str(program), "--se-worker-presence", "--resume", str(root)]
        if sys.platform == "darwin":
            entry = home / "Library/LaunchAgents/ai.superevolve.agent-connect.plist"
            assert plistlib.loads(entry.read_bytes())["ProgramArguments"] == command
        elif sys.platform == "win32":
            entry = next(home.rglob("superevolve-agent-connect.cmd"))
        else:
            entry = config.parent / "systemd/user/superevolve-agent-connect.service"
        assert "--se-worker-presence" in entry.read_text() and settings["key"] not in entry.read_text()
        (root / "stop").touch()
        wait_until(lambda: json.loads((root / "status.json").read_text())["state"] == "stopped")
        (root / "stop").unlink()
        resumed = subprocess.Popen(command, cwd=home, env=env)
        wait_until(lambda: json.loads((root / "status.json").read_text())["pid"] == resumed.pid)
        assert run("agent", "status")["connected"]
        assert run("agent", "disconnect")["disconnected"] and not entry.exists()
        resumed.wait(10)
        assert resumed.returncode == 0
        settings["telemetry"] = False
        settings["services"] = {"eval": f"http://127.0.0.1:{websocket.socket.getsockname()[1]}"}
        path.write_text(json.dumps(settings))
        assert run("bridge", "start", "--model", "demo", "--base-url", settings["api"])["state"] == "online"
        run("bridge", "stop", "--model", "demo")
    finally:
        for status in config.glob("**/status.json"):
            (status.parent / "stop").touch()
        if resumed and resumed.poll() is None:
            resumed.wait(10)
    print("OK: preview, agent, heartbeat, telemetry, resume, disconnect, bridge")


if __name__ == "__main__":
    binary = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(prefix="se smoke ") as tmp, ThreadingHTTPServer(("127.0.0.1", 0), Endpoint) as api, serve(bridge, "127.0.0.1", 0) as ws:
        api.reports, api.commands = [], []
        for service in (api, ws):
            threading.Thread(target=service.serve_forever, daemon=True).start()
        try:
            smoke(binary, Path(tmp), api, ws)
        finally:
            api.shutdown()
            ws.shutdown()

"""What se reports of its commands: the record it keeps, who it is for, how it is turned off, and that
a command's own output and exit code never change with it."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import httpx
import pytest
from se_fake import API, KEY, FakeApi, error, se

from superevolve import telemetry
from superevolve.cli import build_parser

pytestmark = pytest.mark.telemetry
ENV = {"SE_API": API, "SE_KEY": KEY}
RUN = {"GET /v1/workspaces": {"workspaces": []}}


@pytest.fixture
def launched(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    configs: list[dict[str, Any]] = []
    monkeypatch.setattr(telemetry, "launch", configs.append)
    return configs


def records(home: Path) -> list[dict[str, Any]]:
    paths = sorted((home / telemetry.DIRECTORY).glob("*/*.json"), key=lambda path: path.stat().st_mtime_ns)
    return [json.loads(path.read_text(encoding="utf-8")) for path in paths]


def test_a_command_is_recorded_with_the_calls_it_made_and_nothing_that_was_typed(tmp_path, launched):
    api = FakeApi({"GET /v1/eval-runs/{run_id}": [error(503, "unavailable", "private-answer"), error(404, "not_found", "private-answer")]})
    ran = se(["eval", "status", "private-run", "--workspace", "private-workspace"], home=tmp_path, api=api, env={**ENV, "CODEX_THREAD_ID": "private-thread"})
    [record] = records(tmp_path)
    assert (record["command"], record["exit_code"], record["error_code"], record["client"]) == ("eval status", ran.code, "not_found", "codex")
    [call] = record["requests"]
    assert (call["service"], call["operation"], call["calls"], call["failed"], call["status"]) == ("eval", "GET /v1/eval-runs/{run_id}", 2, 2, 404)
    assert re.fullmatch(r"[0-9a-f]{32}", record["conversation"])
    assert "private" not in json.dumps(record) and KEY not in json.dumps(record)
    assert launched[0]["key"] == KEY and launched[0]["workspace_id"] == "private-workspace"


def test_a_line_se_refuses_and_a_help_page_are_recorded_by_the_command_they_name(tmp_path, launched):
    se(["benchmark", "push", "--private-flag"], home=tmp_path, env=ENV)
    se(["eval", "private-word"], home=tmp_path, env=ENV)
    se(["evolve", "start", "--help"], home=tmp_path, env=ENV)
    se(["private-word"], home=tmp_path, env=ENV)
    se(["--version"], home=tmp_path, env=ENV)
    kept = records(tmp_path)
    assert sorted((one["command"], one["exit_code"], one.get("error_code"), one["help"]) for one in kept) == [
        ("benchmark push", 2, "usage", False), ("eval", 2, "usage", False), ("evolve start", 0, None, True)]
    assert "private" not in json.dumps(kept)


def test_every_command_has_a_name_the_service_takes():
    def leaves(parser: argparse.ArgumentParser, names: tuple[str, ...] = ()) -> list[str]:
        area = next((one for one in parser._actions if isinstance(one, argparse._SubParsersAction)), None)
        return [" ".join(names)] if area is None else [leaf for name, child in area.choices.items() for leaf in leaves(child, (*names, name))]
    names = leaves(build_parser())
    assert [name for name in names if len(name) > 64 or not re.fullmatch(r"[a-z][a-z-]*( [a-z][a-z-]*){0,3}", name)] == []
    assert [name for name in names if telemetry.command_name(build_parser(), ["--json", *name.split(), "--quiet"]) != name] == []


@pytest.mark.parametrize("off", [{"SE_TELEMETRY": "0"}, {"SE_TELEMETRY": "off"}, {"DO_NOT_TRACK": "1"}, {"SE_KEY": ""}])
def test_nothing_is_kept_or_said_when_it_is_off_or_there_is_no_key(tmp_path, launched, off):
    ran = se(["workspace", "list"], home=tmp_path, api=FakeApi(RUN), env={**ENV, **off})
    assert "telemetry" not in ran.err and not (tmp_path / telemetry.DIRECTORY).exists() and launched == []


def test_off_drops_what_waits_and_stays_off_until_on(tmp_path, launched):
    se(["workspace", "list"], home=tmp_path, api=FakeApi(RUN), env=ENV)
    assert len(records(tmp_path)) == 1
    assert json.loads(se(["telemetry", "off", "--json"], home=tmp_path, env=ENV).out) == {"enabled": False, "disabled_by": "config"}
    se(["workspace", "list"], home=tmp_path, api=FakeApi(RUN), env=ENV)
    assert records(tmp_path) == []
    assert json.loads(se(["telemetry", "on", "--json"], home=tmp_path, env=ENV).out) == {"enabled": True}
    se(["workspace", "list"], home=tmp_path, api=FakeApi(RUN), env=ENV)
    assert len(records(tmp_path)) == 1
    assert json.loads(se(["telemetry", "status", "--json"], home=tmp_path, env={**ENV, "DO_NOT_TRACK": "1"}).out) == {"enabled": False, "disabled_by": "DO_NOT_TRACK"}


def test_it_is_said_once_before_the_first_record_and_leaves_the_result_alone(tmp_path, launched):
    quiet = se(["workspace", "list", "-q"], home=tmp_path, api=FakeApi(RUN), env=ENV)
    assert quiet.err == "" and records(tmp_path) == []
    first = se(["workspace", "list", "--json"], home=tmp_path, api=FakeApi(RUN), env=ENV)
    assert json.loads(first.out) == RUN["GET /v1/workspaces"]
    assert json.loads(first.err)["notice"]["code"] == "telemetry"
    assert se(["workspace", "list", "--json"], home=tmp_path, api=FakeApi(RUN), env=ENV).err == ""
    assert len(records(tmp_path)) == 2


def test_a_record_that_cannot_be_kept_changes_nothing(tmp_path, launched):
    (tmp_path / ".config" / "superevolve").mkdir(parents=True)
    (tmp_path / telemetry.DIRECTORY).write_text("a file where the directory goes")
    ran = se(["workspace", "list", "--json"], home=tmp_path, api=FakeApi(RUN), env=ENV)
    assert ran.code == 0 and json.loads(ran.out) == RUN["GET /v1/workspaces"]


def test_records_wait_for_the_account_and_workspace_they_belong_to(tmp_path, launched):
    for env in (ENV, {**ENV, "SE_KEY": "sk-another-key-0000"}, {**ENV, "SE_WORKSPACE_ID": "ws_2"}):
        se(["workspace", "list"], home=tmp_path, api=FakeApi(RUN), env=env)
    assert len({config["directory"] for config in launched}) == 3


@pytest.mark.parametrize(("answer", "left"), [
    (httpx.Response(204), 0), (error(400, "invalid_request", "no"), 0), (error(404, "not_found", "an older service"), 0),
    (error(503, "unavailable", "later"), 2), (error(429, "rate_limited", "later"), 2),
])
def test_what_the_service_did_not_take_waits_and_the_rest_goes(tmp_path, launched, answer, left):
    for _ in range(2):
        se(["workspace", "list"], home=tmp_path, api=FakeApi(RUN), env=ENV)
    old = Path(launched[0]["directory"]) / "old.json"
    old.write_text("{}")
    os.utime(old, (time.time() - 8 * 24 * 3600,) * 2)
    api = FakeApi({"POST /v1/cli-usage": answer})
    asyncio.run(telemetry.send(launched[0], api.transport()))
    [body] = api.bodies("POST", "/v1/cli-usage")
    assert len(body["commands"]) == 2 and len(records(tmp_path)) == left


def test_the_process_that_sends_gets_the_key_on_its_standard_input_only(tmp_path):
    got: list[tuple[str | None, Any]] = []

    class Service(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            got.append((self.headers["authorization"], json.loads(self.rfile.read(int(self.headers["content-length"])))))
            self.send_response(204)
            self.end_headers()

        def log_message(self, *args: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Service)
    threading.Thread(target=server.handle_request, daemon=True).start()
    environ = {**{name: value for name, value in os.environ.items() if name in ("PATH", "SYSTEMROOT")}, "HOME": str(tmp_path), "USERPROFILE": str(tmp_path),
               "SE_API": f"http://127.0.0.1:{server.server_port}", "SE_KEY": KEY, "CLAUDECODE": "1"}
    ran = subprocess.run([sys.executable, "-m", "superevolve", "agent", "status", "--json"], env=environ, cwd=tmp_path, capture_output=True, text=True, timeout=30, check=False)
    assert ran.returncode == 0
    until = time.monotonic() + 20
    while (not got or records(tmp_path)) and time.monotonic() < until:
        time.sleep(0.05)
    server.server_close()
    assert got[0][0] == f"Bearer {KEY}"
    assert [(one["command"], one["client"]) for one in got[0][1]["commands"]] == [("agent status", "claude-code")]
    assert records(tmp_path) == []

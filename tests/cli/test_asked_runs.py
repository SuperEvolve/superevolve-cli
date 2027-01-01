"""An evaluation asked for in the cloud and run by an agent of the person's own computer: asked_runs.py on the computer, commands/ask_computer.py where it is asked."""
import argparse
import asyncio
import io
import json
import sys
import time

import httpx
import pytest

from superevolve import asked_runs, cli
from superevolve.asked_runs import AskedRuns, command, environment
from superevolve.commands import ask_computer
from superevolve.comparison import directory, save, snapshot
from superevolve.comparison_tasks import link_task
from superevolve_sdk import Client, Retry

MACHINE = "d" * 32
ASKED = {"id": "lrun_1", "table": "work", "harness": "codex", "model": "gpt-x", "skill": "good", "tasks": ["t1"]}


@pytest.mark.parametrize("wrong", [{"model": "--dangerous"}, {"skill": "../x"}, {"skill": "/etc"}, {"harness": "custom"}, {"tasks": ["-x"]}, {"table": None}])
def test_what_is_asked_becomes_one_command_of_se_and_nothing_else(wrong):
    assert command(ASKED) == ["eval", "run", "work", "--harness", "codex", "--model-source", "own", "-m", "gpt-x", "--skill", "good", "--tasks", "t1"]
    with pytest.raises(ValueError):
        command({**ASKED, **wrong})


def test_a_skill_that_comes_with_the_request_is_given_from_a_folder_of_its_own(tmp_path):
    files = {"SKILL.md": "# v2", "names/list.md": "x"}
    script = "import pathlib, sys; at = pathlib.Path(sys.argv[sys.argv.index('--skill') + 1]); sys.exit(f'{at.name} {(at / \"names/list.md\").read_text()}')"
    assert computer(Service({**ASKED, "skill": "good-2", "skill_files": files}), tmp_path, script)[-1] == {"state": "failed", "note": "good-2 x"}
    for wrong in ("../x", "/etc/x", ".hidden/x", "a//b", "C:/x", "a\\b"):
        with pytest.raises(ValueError):
            asked_runs.unpacked({**ASKED, "skill_files": {**files, wrong: "x"}}, tmp_path / "place")
    assert not (tmp_path / "x").exists()


def test_a_run_is_of_the_account_the_computer_is_connected_with(tmp_path):
    config = {"home": str(tmp_path), "workspace_id": "ws_1"}
    (tmp_path / ".config/superevolve").mkdir(parents=True)
    file = tmp_path / ".config/superevolve/config.json"
    file.write_text(json.dumps({"api": "https://x.test", "key": "se_a"}))
    assert "SE_KEY" not in environment(config, "se_a", "https://x.test", {})
    assert environment(config, "se_b", "https://y.test", {})["SE_KEY"] == "se_b" and environment(config, "se_a", None, {})["SE_WORKSPACE_ID"] == "ws_1"


class Service:
    def __init__(self, *waiting):
        self.waiting, self.said, self.started = list(waiting), [], []

    def __call__(self, request):
        path = request.url.path
        if path.endswith("/start"):
            self.started.append(path.split("/")[-2])
            self.waiting = [one for one in self.waiting if one["id"] != self.started[-1]]
            return httpx.Response(204)
        if request.method == "PUT":
            self.said.append(json.loads(request.content))
            return httpx.Response(204)
        return httpx.Response(200, json={"runs": self.waiting})


def computer(service, tmp_path, script, *, until=None):
    async def main():
        async with Client(base_url="https://x.test", api_key="se_a", transport=httpx.MockTransport(service), retry=Retry(attempts=1)) as client:
            runs = AskedRuns(client, {"machine_id": MACHINE}, tmp_path, {}, [sys.executable, "-c", script])
            await runs.look()
            if until:
                await until(runs)
                await runs.close()
            elif runs.task:
                await runs.task
    asyncio.run(main())
    return service.said


def test_the_oldest_is_run_and_what_it_says_is_passed_on(tmp_path, monkeypatch):
    monkeypatch.setattr(asked_runs, "ALIVE_SECONDS", 0.2)
    service = Service({**ASKED, "id": "lrun_2"}, ASKED)
    said = computer(service, tmp_path, "import sys, time; print('1/1', sys.argv[3], file=sys.stderr, flush=True); time.sleep(1)")
    assert service.started == ["lrun_1"] and {"state": "running", "note": "1/1 work"} in said and said[-1] == {"state": "done"}


def test_a_failure_says_why_and_a_stop_ends_the_agent(tmp_path):
    assert computer(Service(ASKED), tmp_path, "import sys; sys.exit('se: no such table')")[-1] == {"state": "failed", "note": "se: no such table"}
    assert computer(Service({**ASKED, "model": "--x"}), tmp_path, "")[-1]["state"] == "failed"

    async def soon(runs):
        assert runs.busy and await runs.look() and len(service.started) == 1  # One at a time.
        await asyncio.sleep(0.5)
    service, began = Service(ASKED, {**ASKED, "id": "lrun_0"}), time.monotonic()
    assert computer(service, tmp_path, "import time; time.sleep(60)", until=soon)[-1]["state"] == "failed" and time.monotonic() - began < 20


@pytest.fixture
def ask(tmp_path, monkeypatch):
    monkeypatch.setattr(ask_computer, "LOOK_SECONDS", 0.01)
    monkeypatch.setattr(ask_computer, "ALLOW_SECONDS", 0.05)
    page, _ = snapshot({"title": "Work", "columns": ["Task", "Expected", "First"], "case_ids": ["t1", "t2"], "rows": [{"original": one, "before": "x", "after": "y"} for one in ("one", "two")]})
    save(directory(tmp_path), page, task="work")
    link_task(directory(tmp_path), page, "work", "Work")

    def go(*more, agents=("codex",), states=("asking", "waiting", "running", "done"), open_runs=(), **fields):
        states, posted = list(states), []

        def answer(request):
            path = request.url.path
            if path == "/v1/local-agents":
                return httpx.Response(200, json={"agents": [{"kind": one, "mine": True, "machine": {"id": MACHINE, "name": "laptop"}, "skills": [{"name": "good"}]} for one in agents]})
            if path == "/v1/local-agents/runs":
                return httpx.Response(200, json={"runs": list(open_runs)})
            if "/local-agents/" not in path:
                return httpx.Response(404, json={"error": {"code": "not_found", "message": "no"}})
            if request.method == "POST":
                posted.append(json.loads(request.content))
            state = states.pop(0) if len(states) > 1 else states[0]
            return httpx.Response(200, json={"id": "lrun_1", "machine_id": MACHINE, "state": state, **fields})
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(["eval", "run", "work", "--harness", "codex", "--model-source", "own", *more, "--json"], home=tmp_path, cwd=tmp_path, stdin=io.StringIO(), stdout=out, stderr=err, transport=httpx.MockTransport(answer),
                        environ={"LC_ALL": "en", "SE_TELEMETRY": "0", "SE_SESSION_ID": "s", "SE_API": "https://x.test", "SE_KEY": "se_a"})
        return (json.loads(out.getvalue()) if code == 0 else json.loads(err.getvalue().strip().splitlines()[-1])["error"]), posted
    return go


def test_the_persons_computer_is_asked_and_the_table_comes_back(ask):
    done, posted = ask("-m", "gpt-x", "--skill", "good", "--tasks", "t1")
    assert posted == [{"table": "work", "harness": "codex", "model": "gpt-x", "skill": "good", "tasks": ["t1"]}]
    assert (done["task_id"], done["computer"], done["run_id"]) == ("work", "laptop", "lrun_1")
    # The same command again waits for the run it asked for before.
    assert ask(open_runs=[{"id": "lrun_1", "machine_id": MACHINE, "state": "running", "table": "work", "harness": "codex"}], states=["done"])[1] == []


def test_a_skill_written_in_the_conversation_goes_with_the_request(ask, tmp_path):
    folder = tmp_path / "v2"
    (folder / ".git").mkdir(parents=True)
    (folder / ".git/config").write_text("no")
    (folder / "SKILL.md").write_text("---\nname: good-2\ndescription: d\n---\nnew")
    posted = ask("--skill", "./v2")[1][0]
    assert (posted["skill"], list(posted["skill_files"]), len(posted["skill_digest"])) == ("good-2", ["SKILL.md"], 64)
    kept = {key: posted[key] for key in ("table", "harness", "skill", "skill_digest")}
    assert ask("--skill", "./v2", open_runs=[{"id": "lrun_1", "machine_id": MACHINE, "state": "running", **kept}], states=["done"])[1] == []
    (folder / "SKILL.md").write_text("---\nname: good\ndescription: d\n---\nnew")
    assert ask("--skill", "./v2")[0]["code"] == "skill_name_taken"  # The agent would read the one it has.
    (folder / "logo.bin").write_bytes(b"\xff\xfe")
    assert ask("--skill", "./v2")[0]["code"] == "invalid_input"


def test_what_keeps_it_from_running_is_said(ask):
    assert ask(agents=())[0]["code"] == "computer_offline" and ask(agents=("cursor",))[0]["code"] == "computer_offline"
    assert ask("--skill", "other")[0]["code"] == "skill_not_there"
    assert ask(states=["asking"])[0]["code"] == "permission_needed" and ask(states=["asking", "refused"])[0]["code"] == "permission_refused"
    failed = ask(states=["failed"], reason="computer_lost")[0]
    assert failed["code"] == "computer_run_failed" and "offline" in failed["message"]
    assert ask("--ak", "deadline_sec=5")[0]["code"] == "usage"


def test_only_an_agent_with_its_own_account_is_asked_for():
    assert ask_computer.can_ask(argparse.Namespace(model_source="own", harness="claude"))
    assert not any(ask_computer.can_ask(argparse.Namespace(model_source=source, harness=harness)) for source, harness in (("platform", "codex"), ("own", "opencode"), ("own", "custom")))

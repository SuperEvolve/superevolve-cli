"""`se eval run TASK --local --driver AGENT`: an agent of this computer answers each question in a session of its own (comparison_local.py)."""
import ast
import io
import json
import os
import sys

import pytest

from superevolve import cli
from superevolve.comparison import directory, read, save, snapshot, versions
from superevolve.comparison_local import _pair, child_environment
from superevolve.comparison_outputs import outputs
from superevolve.comparison_tasks import link_task

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the stand-in agents are scripts")

# Both stand-ins answer with what they were given, so that a test sees what a session saw.
AGENT = '''#!{python}
import json, os, pathlib, sys
args = sys.argv[1:]
if args == ["--version"]:
    print("agent {version}"); sys.exit()
asked = sys.stdin.read()
seen = sorted(str(p) for p in pathlib.Path(".").rglob("*") if p.is_file())
reply = json.dumps({{"asked": asked, "seen": seen, "keys": [k for k in os.environ if k.startswith(("SE_", "CLAUDECODE"))], "lent": os.environ.get("ANTHROPIC_BASE_URL", os.environ.get("RUN_MODEL_URL", "")), "version": "{version}", "args": args}})
if "plot" in asked:
    pathlib.Path("out").mkdir(); pathlib.Path("out/plot.csv").write_text("x")
codex = args[0] == "exec"
if args[0] == "run":
    part = {{"messageID": "2", "text": os.environ["PWD"] + " " + os.getcwd()}}
    print(json.dumps({{"type": "text", "part": {{"messageID": "1", "text": "Working on it"}}}}))
    print(json.dumps({{"type": "text", "part": part}})); sys.exit()
if "nested" in asked:
    print(json.dumps({{"type": "item", "output": "sandbox-exec: sandbox_apply: Operation not permitted"}}))
bad = "break" in asked
if "peek" in asked:
    print(json.dumps({{"type": "item", "output": asked.split()[-1]}}))
if codex:
    if bad:
        print(json.dumps({{"type": "turn.failed", "error": {{"message": json.dumps({{"error": {{"message": "needs a newer version"}}}})}}}})); sys.exit(1)
    pathlib.Path(args[args.index("-o") + 1]).write_text(reply)
    print(json.dumps({{"type": "turn.completed"}}))
else:
    print(json.dumps({{"type": "system", "subtype": "init", "model": "claude-actual"}}))
    print(json.dumps({{"type": "result", "subtype": "success", "is_error": bad, "result": "no credit" if bad else reply}}))
'''


@pytest.fixture
def run(tmp_path, monkeypatch):
    monkeypatch.setattr("superevolve.comparison_local.refused", lambda *_asked: "")
    home, bin_ = tmp_path / "home", tmp_path / "bin"
    home.mkdir()
    bin_.mkdir()

    def program(name, version="1.0"):
        path = bin_ / name
        path.write_text(AGENT.format(python=sys.executable, version=version))
        path.chmod(0o755)
        return path

    program("codex")
    program("claude")
    root = directory(home)

    def table(asks, runs=True):
        page, _ = snapshot({"title": "Work", "columns": ["Task", "Expected", "First"], "case_ids": [str(n) for n in range(len(asks))],
                            **({"runs": [{"id": "mine"}, {"id": "first"}]} if runs else {}), "rows": [{"original": one, "before": "SECRET", "after": "tried"} for one in asks]})
        save(root, page, task="work")
        link_task(root, page, "work", "Work")

    def go(*more, **environ):
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(["eval", "run", "work", "--local", *more, "--json"], home=home, cwd=tmp_path, environ={"LC_ALL": "en", "SE_TELEMETRY": "0", "PATH": str(bin_), "CLAUDECODE": "1", **environ},
                        stdin=io.StringIO(), stdout=out, stderr=err)
        return json.loads(out.getvalue()) if code == 0 else json.loads(err.getvalue())["error"]

    def column(done):
        return [row["after"] for row in json.loads(read(root, done["view_id"]))["rows"]]
    go.root, go.home, go.table, go.program, go.column = root, home, table, program, column
    return go


def skill(folder, text="Do it well."):
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(f"---\nname: {folder.name}\ndescription: Does it.\nversion: 2\n---\n{text}\n")
    return folder


@pytest.mark.parametrize(("agent", "called", "place", "model"), [("codex", "$good ", ".agents", "Asked For"), ("claude", "/good ", ".claude", "Claude Actual")])
def test_each_question_gets_a_session_that_sees_the_skill_and_nothing_else(run, tmp_path, agent, called, place, model):
    run.table(["one", "plot two"])
    skill(tmp_path / "good")
    done = run("--driver", agent, "--skill", "good", "-m", "asked-for")
    assert done["run"] | {"id": ""} == {"id": "", "model": model, "harness": {"codex": "Codex", "claude": "Claude Code"}[agent], "prompt": "good 2"} and done["answered"] == 2
    said = [json.loads(one) for one in run.column(done)]
    assert [one["asked"] for one in said] == [called + "one", called + "plot two"]
    assert all(one["seen"] == [f"{place}/skills/good/SKILL.md"] and one["keys"] == [] for one in said)
    page = json.loads(read(run.root, done["view_id"]))
    assert [file["name"] for file in outputs(run.root, done["view_id"], page)["2.after"]["files"]] == ["out/plot.csv"]


def test_what_failed_is_told_and_the_rest_is_kept(run):
    (run.root / ("f" * 40)).mkdir(parents=True)  # Named in what the session printed, wherever it was listed from.
    run.table(["one", "break", "peek " + "f" * 40])
    done = run("--driver", "codex", "-m", "m")
    assert done["answered"] == 1 and done["failed"][0] == {"case": "1", "reason": "needs a newer version"} and "saved tables" in done["failed"][1]["reason"]
    assert run("--driver", "claude", "--tasks", "1")["message"].endswith("no credit")
    assert len(versions(run.root)) == 2


def test_a_skill_the_agent_has_is_not_given_again_and_never_mistaken_for_another(run, tmp_path):
    run.table(["one"])
    skill(run.home / ".claude/skills/good")
    done = run("--driver", "claude", "--skill", "good")
    assert json.loads(run.column(done)[0])["seen"] == []
    assert "another skill named good" in run("--driver", "claude", "--skill", str(skill(tmp_path / "x/good", "Otherwise.")))["message"]
    assert json.loads(run.column(run("--driver", "codex", "-m", "m", "--skill", "good"))[0])["seen"] == [".agents/skills/good/SKILL.md"]  # Another agent's.


@pytest.mark.parametrize(("more", "said"), [
    (("--driver", "codex"), "--model"), (("--driver", "codex", "-m", "m", "--tasks", "9"), "not in table work"), (("--driver", "codex", "-m", "m", "--skill", "none"), "No such skill"),
    (("--driver", "codex", "-m", "m", "--split", "dev"), "do not go with --local"), (("-m", "m"), "--local needs --driver"), (("--driver", "dsh"), "--local needs --driver"), (("--driver", "codex", "-m", "m", "-k", "2"), "do not go with --local"),
    (("--driver", "codex", "-m", "bridge/m"), "to the cloud"), (("--driver", "custom", "-m", "m"), "needs --command"), (("--driver", "codex", "-m", "m", "--command", "x"), "needs --command"),
    (("--driver", "codex", "-m", "m", "--ak", "tools=true"), "deadline_sec only"), (("--driver", "custom", "--command", "cat", "--state-dir", ".config", "-m", "m"), "--state-dir is"),
    (("--driver", "custom", "--command", "cat"), "give one with --model"), (("--driver", "codex", "-m", "platform/ark/m"), "se login"),
])
def test_what_cannot_be_run_is_refused(run, more, said):
    run.table(["one"])
    assert said in run(*more)["message"] and len(versions(run.root)) == 1


def test_nothing_is_started_for_a_table_that_takes_no_column(run, tmp_path):
    run.table(["one"], runs=False)
    started = tmp_path / "started"
    trap = tmp_path / "trap"
    trap.write_text(f"#!/bin/sh\ntouch {started}\n")
    trap.chmod(0o755)
    assert "cannot be added" in run("--driver", "codex", "-m", "m", SE_CODEX_PROGRAM=str(trap))["message"] and not started.exists()


def test_the_program_is_the_named_one_or_the_newest(run, monkeypatch):
    run.table(["one"])
    from superevolve import comparison_local
    newer = run.program("codex-app", "1.10")
    launcher = comparison_local.LAUNCHERS["codex"]
    monkeypatch.setitem(comparison_local.LAUNCHERS, "codex", comparison_local.Launcher(launcher.reads, ("codex", str(newer)), *[getattr(launcher, name) for name in ("skills", "call", "command", "read", "tells_model")]))
    assert json.loads(run.column(run("--driver", "codex", "-m", "m"))[0])["version"] == "1.10"
    assert json.loads(run.column(run("--driver", "codex", "-m", "m", SE_CODEX_PROGRAM="codex"))[0])["version"] == "1.0"
    assert "names no program" in run("--driver", "codex", "-m", "m", SE_CODEX_PROGRAM="gone")["message"]
    assert "not on this computer" in run("--driver", "claude", PATH=os.devnull)["message"]


def test_a_row_of_two_cells_is_a_name_and_its_description():
    assert _pair("| Name | Why |") == {"reply": "Name", "description": "Why"} == _pair("| a | b |\n|---|---|\n| Name | Why |")
    assert _pair("plain | text") == {"reply": "plain | text"}


def test_a_new_session_keeps_the_sign_in_and_not_the_session_it_came_from():
    assert child_environment({"CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": "x", "CLAUDE_CODE_USE_BEDROCK": "1", "SE_KEY": "k", "HTTPS_PROXY": "p"}) == {"CLAUDE_CODE_USE_BEDROCK": "1", "HTTPS_PROXY": "p"}


def test_codex_is_kept_from_the_saved_answers_by_the_sandbox_its_config_uses(run):
    run.table(["one"])
    args = json.loads(run.column(run("--driver", "codex", "-m", "m"))[0])["args"]
    assert "-s" not in args and '"~/.config/superevolve"="deny"' in args[args.index('default_permissions="se-run"') + 2]
    (run.home / ".codex").mkdir()
    (run.home / ".codex/config.toml").write_text('sandbox_mode = "danger-full-access"\n')
    args = json.loads(run.column(run("--driver", "codex", "-m", "m"))[0])["args"]
    assert args[args.index("-s") + 1] == "workspace-write" and "default_permissions" not in " ".join(args)


def test_a_session_whose_commands_could_not_run_does_not_count(run):
    run.table(["nested"])
    said = run("--driver", "codex", "-m", "m")["message"]
    assert "inside the sandbox of another agent" in said and "outside the sandbox" in said


def test_codex_gets_a_home_it_can_write_where_its_own_is_closed(run, tmp_path):
    from superevolve.comparison_local import _codex_home
    real = run.home / ".codex"
    real.mkdir()
    (real / "auth.json").write_text("{}")
    assert _codex_home(run.home, {}, tmp_path) == {}
    real.chmod(0o500)
    try:
        own = _codex_home(run.home, {}, tmp_path)["CODEX_HOME"]
    finally:
        real.chmod(0o700)
    assert os.readlink(own + "/auth.json") == str(real / "auth.json")


@pytest.mark.skipif(sys.platform != "darwin", reason="the sandbox se gives an agent is macOS's")
def test_opencode_works_in_the_sessions_own_directory_and_only_its_last_message_is_the_answer(run):
    run.table(["one"])
    run.program("opencode")
    place, really = run.column(run("--driver", "opencode", "-m", "a/b"))[0].split()
    assert place == really and place.endswith("/1")


def test_an_agent_without_a_sandbox_is_not_started_where_se_has_none_to_give(run, monkeypatch):
    run.table(["one"])
    run.program("opencode")
    monkeypatch.setattr("superevolve.comparison_local.SEATBELT", "/usr/bin/false")
    assert "no sandbox of its own" in run("--driver", "opencode", "-m", "a/b")["message"]


@pytest.mark.skipif(sys.platform != "darwin", reason="the sandbox se gives an agent is macOS's")
def test_workbuddy_answers_with_a_model_of_the_platform_and_never_sees_the_key(run, tmp_path, monkeypatch):
    from dataclasses import replace

    from superevolve import comparison_local
    script = tmp_path / "cli.mjs"
    script.write_text("")
    node = run.home / ".workbuddy/binaries/node/platforms/any/versions/22/bin"
    node.mkdir(parents=True)
    (node / "node").write_text(f"""#!{sys.executable}
import json, os, pathlib, sys
place = pathlib.Path(os.environ["CODEBUDDY_CONFIG_DIR"])
offered = json.loads((place / "models.json").read_text())["models"][0]
seen = json.dumps([offered, dict(os.environ)])
read = "reads" in sys.stdin.read()
print(json.dumps({{"type": "system", "subtype": "init", "model": "custom-local:" + offered["id"]}}))
if read:
    print(json.dumps({{"message": {{"content": [{{"type": "tool_use", "name": "Skill", "id": "1"}}]}}}}))
    print(json.dumps({{"message": {{"content": [{{"type": "tool_result", "tool_use_id": "1", "content": "text"}}]}}}}))
print(json.dumps({{"type": "result", "subtype": "success", "result": json.dumps({{"key": "ACCOUNT-KEY" in seen, "url": offered["url"]}})}}))
""")
    (node / "node").chmod(0o755)
    monkeypatch.setitem(comparison_local.LAUNCHERS, "workbuddy", replace(comparison_local.LAUNCHERS["workbuddy"], programs=(str(script),)))
    skill = tmp_path / "naming"
    skill.mkdir()
    (skill / "SKILL.md").write_text("---\nname: naming\ndescription: d\n---\n")
    run.table(["reads", "skips"])
    site = {"SE_API": "http://test-platform.invalid", "SE_KEY": "ACCOUNT-KEY"}
    done = run("--driver", "workbuddy", "-m", "ark/m", "--skill", str(skill), **site)
    assert (done["run"]["harness"], done["run"]["model"], done["answered"]) == ("WorkBuddy", "M", 1)
    assert done["failed"] == [{"case": "1", "reason": "it did not read the skill naming"}]
    told = json.loads(run.column(done)[0])
    assert told["key"] is False and told["url"].startswith("http://127.0.0.1:")
    assert "run se login" in run("--driver", "workbuddy", "-m", "ark/m")["message"]


def test_a_lent_model_is_the_named_one_for_the_runs_token_only():
    import httpx

    from superevolve.comparison_models import CHAT, address_of, lent
    assert address_of("https://test-platform.example.com/x") == "https://test-model.example.com"
    seen = []

    def platform(request):
        seen.append((str(request.url), request.headers["authorization"], json.loads(request.content)))
        return httpx.Response(402, json={"error": {"message": "no credits"}}) if len(seen) > 1 else httpx.Response(200, text="data: hi\n\n", headers={"content-type": "text/event-stream"})

    with lent("https://test-model.example.com", "KEY", "ark/m", httpx.MockTransport(platform)) as (url, token), httpx.Client(trust_env=False) as client:
        signed = {"authorization": f"Bearer {token}"}
        assert client.post(url + CHAT, json={"model": "dear", "messages": []}, headers=signed).text == "data: hi\n\n"
        assert seen == [("https://test-model.example.com/v1/chat/completions", "Bearer KEY", {"model": "ark/m", "messages": []})]
        assert client.post(url + CHAT, json={}, headers=signed).status_code == 402
        assert client.post(url + CHAT, json={}).status_code == 401 and client.post(url + CHAT, json={}, headers={"x-api-key": token}).status_code == 402
        assert client.post(url + "/other", json={}, headers=signed).status_code == 404
        assert client.post(url + CHAT, content=b"[]", headers=signed).status_code == 400
        assert len(seen) == 3


@pytest.mark.skipif(sys.platform != "darwin", reason="only macOS starts no sandbox inside another")
@pytest.mark.parametrize(("closed", "confined"), [(True, True), (False, False)])
def test_the_sandbox_around_se_stands_in_for_the_agents_own_only_where_it_closes_the_home(run, monkeypatch, tmp_path, closed, confined):
    import asyncio

    from superevolve import comparison_local as local
    monkeypatch.setattr(local, "SEATBELT", "/usr/bin/false")
    run.home.chmod(0o500 if closed else 0o700)
    try:
        assert asyncio.run(local._confined(tmp_path, run.home, os.environ)) is confined
    finally:
        run.home.chmod(0o700)
    for kind, off in (("codex", "danger-full-access"), ("claude-code", '{"sandbox": {"enabled": false}')):
        command = " ".join(local.LAUNCHERS[kind].command("p", "m", tmp_path, False, confined))
        assert (off in command) is confined


def test_a_model_that_takes_no_calls_is_said_before_anything_starts(run, monkeypatch):
    import httpx

    from superevolve import comparison_local as local
    from superevolve.comparison_models import CHAT, MESSAGES, RESPONSES
    from superevolve.comparison_models import refused as asks
    monkeypatch.setattr("superevolve.comparison_models.time.sleep", lambda _seconds: None)
    seen = []

    def platform(request):
        seen.append(request.url.path)
        status = {MESSAGES: 503, RESPONSES: 402, CHAT: 200}[request.url.path]
        return httpx.Response(status, json={"error": {"message": "not now"}})
    told = [asks("https://m.example.com", "KEY", "ark/m", path, httpx.MockTransport(platform)) for path in (MESSAGES, RESPONSES, CHAT)]
    assert told == ["503 not now", "402 not now", ""] and seen == [MESSAGES, MESSAGES, RESPONSES, CHAT]

    monkeypatch.setattr(local, "refused", lambda _url, _key, model, path: f"503 {model} {path}")
    run.table(["one"])
    site = {"SE_API": "http://test-platform.invalid", "SE_KEY": "ACCOUNT-KEY"}
    said = run("--driver", "claude", "-m", "platform/ark/m", SE_CLAUDE_CODE_PROGRAM="gone", **site)
    assert said["code"] == "model_unavailable" and f"503 ark/m {MESSAGES}" in said["message"]


def test_a_dry_run_starts_nothing(run):
    run.table(["one", "two"])
    done = run("--driver", "codex", "-m", "m", "-l", "1", "--dry-run", SE_CODEX_PROGRAM="gone")
    assert (done["trials"], done["tasks"], len(versions(run.root))) == (1, ["0"], 1)


def test_the_agent_and_the_model_are_chosen_apart(run):
    run.table(["one"])
    site = {"SE_API": "http://test-platform.invalid", "SE_KEY": "ACCOUNT-KEY"}
    for driver, model in (("codex", "M"), ("claude", "Claude Actual")):
        done = run("--driver", driver, "-m", "platform/ark/m", **site)
        said = json.loads(run.column(done)[0])
        assert said["lent"].startswith("http://127.0.0.1:") and "platform/" not in " ".join(said["args"]) and done["run"]["model"] == model
    assert json.loads(run.column(run("--driver", "codex", "-m", "ark/m", **site))[0])["lent"] == ""


@pytest.mark.skipif(sys.platform != "darwin", reason="the sandbox se gives an agent is macOS's")
def test_any_program_can_be_the_agent(run, tmp_path):
    run.table(["one", "break"])
    skill(tmp_path / "good")
    (tmp_path / "mine.py").write_text("""import os, pathlib, sys
asked = sys.stdin.read()
if "break" in asked:
    sys.exit("no luck")
def writes(place):
    try:
        (pathlib.Path(place) / "x").write_text("x"); return True
    except OSError:
        return False
home = pathlib.Path(sys.argv[2])
print([sys.argv[1], asked, pathlib.Path(".agents/skills/good/SKILL.md").is_file(), writes(home), writes(home / ".mine")])
""")
    (run.home / ".mine").mkdir()
    done = run("--driver", "custom", "--command", f"{sys.executable} mine.py {{model}} {run.home}", "--state-dir", ".mine", "-m", "m", "--skill", "good")
    assert done["failed"] == [{"case": "1", "reason": "no luck"}]
    assert (done["run"]["harness"], done["run"]["prompt"]) == ("mine.py", "good 2 (use not confirmed)")
    model, asked, skilled, home, state = ast.literal_eval(run.column(done)[0])
    assert (model, skilled, state) == ("m", True, True) and asked.endswith("one")
    if not str(run.home.resolve()).startswith(("/private/var/folders", "/private/tmp")):
        assert home is False


def test_what_only_runs_here_is_refused_in_the_cloud(run, tmp_path):
    for more in (["--skill", "x"], ["--driver", "workbuddy"], ["-m", "platform/ark/m"]):
        err = io.StringIO()
        assert cli.main(["eval", "run", "bench", *more, "--json"], home=run.home, cwd=tmp_path, environ={"LC_ALL": "en", "SE_TELEMETRY": "0"}, stdin=io.StringIO(), stdout=io.StringIO(), stderr=err) != 0
        assert "--local" in json.loads(err.getvalue())["error"]["message"]

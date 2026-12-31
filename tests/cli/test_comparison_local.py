"""`se eval table TASK --run AGENT`: an agent of this computer answers each question in a session of its own (comparison_local.py)."""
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
reply = json.dumps({{"asked": asked, "seen": seen, "keys": [k for k in os.environ if k.startswith(("SE_", "CLAUDECODE"))], "version": "{version}", "args": args}})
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
def run(tmp_path):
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
        code = cli.main(["eval", "table", "work", *more, "--json"], home=home, cwd=tmp_path, environ={"LC_ALL": "en", "SE_TELEMETRY": "0", "PATH": str(bin_), "CLAUDECODE": "1", **environ},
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


@pytest.mark.parametrize(("agent", "called", "place", "model"), [("codex", "$good ", ".agents", "asked-for"), ("claude-code", "/good ", ".claude", "claude-actual")])
def test_each_question_gets_a_session_that_sees_the_skill_and_nothing_else(run, tmp_path, agent, called, place, model):
    run.table(["one", "plot two"])
    skill(tmp_path / "good")
    done = run("--run", agent, "--skill", "good", "-m", "asked-for")
    assert done["run"] | {"id": ""} == {"id": "", "model": model, "harness": {"codex": "Codex", "claude-code": "Claude Code"}[agent], "prompt": "good 2"} and done["answered"] == 2
    said = [json.loads(one) for one in run.column(done)]
    assert [one["asked"] for one in said] == [called + "one", called + "plot two"]
    assert all(one["seen"] == [f"{place}/skills/good/SKILL.md"] and one["keys"] == [] for one in said)
    page = json.loads(read(run.root, done["view_id"]))
    assert [file["name"] for file in outputs(run.root, done["view_id"], page)["2.after"]["files"]] == ["out/plot.csv"]


def test_what_failed_is_told_and_the_rest_is_kept(run):
    (run.root / ("f" * 40)).mkdir(parents=True)  # Named in what the session printed, wherever it was listed from.
    run.table(["one", "break", "peek " + "f" * 40])
    done = run("--run", "codex", "-m", "m")
    assert done["answered"] == 1 and done["failed"][0] == {"case": "1", "reason": "needs a newer version"} and "saved tables" in done["failed"][1]["reason"]
    assert run("--run", "claude-code", "--case", "1")["message"].endswith("no credit")
    assert len(versions(run.root)) == 2


def test_a_skill_the_agent_has_is_not_given_again_and_never_mistaken_for_another(run, tmp_path):
    run.table(["one"])
    skill(run.home / ".claude/skills/good")
    done = run("--run", "claude-code", "--skill", "good")
    assert json.loads(run.column(done)[0])["seen"] == []
    assert "another skill named good" in run("--run", "claude-code", "--skill", str(skill(tmp_path / "x/good", "Otherwise.")))["message"]
    assert json.loads(run.column(run("--run", "codex", "-m", "m", "--skill", "good"))[0])["seen"] == [".agents/skills/good/SKILL.md"]  # Another agent's.


@pytest.mark.parametrize(("more", "said"), [
    (("--run", "codex"), "--model"), (("--run", "codex", "-m", "m", "--case", "9"), "No such question"), (("--run", "codex", "-m", "m", "--skill", "none"), "No such skill"),
    (("--run", "codex", "-m", "m", "--questions"), "--run goes with"), (("-m", "m"), "go with --run"),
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
    assert "cannot be added" in run("--run", "codex", "-m", "m", SE_CODEX_PROGRAM=str(trap))["message"] and not started.exists()


def test_the_program_is_the_named_one_or_the_newest(run, monkeypatch):
    run.table(["one"])
    from superevolve import comparison_local
    newer = run.program("codex-app", "1.10")
    launcher = comparison_local.LAUNCHERS["codex"]
    monkeypatch.setitem(comparison_local.LAUNCHERS, "codex", comparison_local.Launcher(launcher.reads, ("codex", str(newer)), *[getattr(launcher, name) for name in ("skills", "call", "command", "read", "tells_model")]))
    assert json.loads(run.column(run("--run", "codex", "-m", "m"))[0])["version"] == "1.10"
    assert json.loads(run.column(run("--run", "codex", "-m", "m", SE_CODEX_PROGRAM="codex"))[0])["version"] == "1.0"
    assert "names no program" in run("--run", "codex", "-m", "m", SE_CODEX_PROGRAM="gone")["message"]
    assert "not on this computer" in run("--run", "claude-code", PATH=os.devnull)["message"]


def test_a_row_of_two_cells_is_a_name_and_its_description():
    assert _pair("| Name | Why |") == {"reply": "Name", "description": "Why"} == _pair("| a | b |\n|---|---|\n| Name | Why |")
    assert _pair("plain | text") == {"reply": "plain | text"}


def test_a_new_session_keeps_the_sign_in_and_not_the_session_it_came_from():
    assert child_environment({"CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": "x", "CLAUDE_CODE_USE_BEDROCK": "1", "SE_KEY": "k", "HTTPS_PROXY": "p"}) == {"CLAUDE_CODE_USE_BEDROCK": "1", "HTTPS_PROXY": "p"}


def test_codex_is_kept_from_the_saved_answers_by_the_sandbox_its_config_uses(run):
    run.table(["one"])
    args = json.loads(run.column(run("--run", "codex", "-m", "m"))[0])["args"]
    assert "-s" not in args and '"~/.config/superevolve"="deny"' in args[args.index('default_permissions="se-run"') + 2]
    (run.home / ".codex").mkdir()
    (run.home / ".codex/config.toml").write_text('sandbox_mode = "danger-full-access"\n')
    args = json.loads(run.column(run("--run", "codex", "-m", "m"))[0])["args"]
    assert args[args.index("-s") + 1] == "workspace-write" and "default_permissions" not in " ".join(args)


def test_a_session_whose_commands_could_not_run_does_not_count(run):
    run.table(["nested"])
    said = run("--run", "codex", "-m", "m")["message"]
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
    place, really = run.column(run("--run", "opencode", "-m", "a/b"))[0].split()
    assert place == really and place.endswith("/1")


def test_an_agent_without_a_sandbox_is_not_started_where_se_has_none_to_give(run, monkeypatch):
    run.table(["one"])
    run.program("opencode")
    monkeypatch.setattr("superevolve.comparison_local.SEATBELT", "/usr/bin/false")
    assert "no sandbox of its own" in run("--run", "opencode", "-m", "a/b")["message"]


def test_the_app_of_workbuddy_brings_its_command_line_and_its_directory(run, tmp_path, monkeypatch):
    from dataclasses import replace

    from superevolve import comparison_local
    script = tmp_path / "cli.mjs"
    script.write_text("")
    node = run.home / ".workbuddy/binaries/node/platforms/any/versions/22/bin"
    node.mkdir(parents=True)
    (node / "node").write_text(f"""#!{sys.executable}
import json, os
print(json.dumps({{"type": "system", "subtype": "init", "model": "auto"}}))
print(json.dumps({{"type": "result", "subtype": "success", "result": os.environ["CODEBUDDY_CONFIG_DIR"]}}))
""")
    (node / "node").chmod(0o755)
    monkeypatch.setitem(comparison_local.LAUNCHERS, "workbuddy", replace(comparison_local.LAUNCHERS["workbuddy"], programs=(str(script),)))
    run.table(["one"])
    done = run("--run", "workbuddy", CODEBUDDY_SESSION_ID="outer")
    assert run.column(done) == [str(run.home / ".workbuddy")] and done["run"]["harness"] == "WorkBuddy"
    (node / "node").write_text(f"""#!{sys.executable}
print('{{"type": "result", "subtype": "error_during_execution", "is_error": true, "errors": ["Authentication required. Please use /login"]}}')
""")
    assert run("--run", "workbuddy")["message"].startswith("Sign in to WorkBuddy")

"""se doctor checks one thing at a time and says which failed; se completion prints the shell's code."""

import os
import subprocess
import sys

from se_fake import API, KEY, FakeApi, account, dropped, error, se

from superevolve import __version__

WORKSPACES = {"workspaces": [{"workspace_id": "ws_1", "account_id": "acct_1", "name": "Main", "is_default": True},
                             {"workspace_id": "ws_2", "account_id": "acct_1", "name": "Lab", "is_default": False}]}


def healthy() -> FakeApi:
    return FakeApi({
        "GET /v1/accounts/current": account(),
        "GET /v1/runtimes": {"runtimes": []},
        "GET /molt/v1/scenarios": {"scenarios": []},
        "GET /autobench/v1/jobs": {"jobs": []},
        "GET /v1/workspaces": WORKSPACES,
    })


def statuses(ran) -> dict[str, str]:
    return {check["check"]: check["status"] for check in ran.json()["checks"]}


def test_doctor_passes_each_check_when_se_can_work_from_here(tmp_path):
    env = {"SE_API": API, "SE_KEY": KEY, "PATH": os.environ["PATH"]}
    ran = se(["doctor", "--json"], home=tmp_path, api=healthy(), env=env)
    assert ran.code == 0, ran.err
    assert statuses(ran) == {"config": "pass", "address": "pass", "key": "pass", "key_valid": "pass", "service:eval": "pass",
                             "service:molt": "pass", "service:autobench": "pass", "workspace": "pass", "git": "pass", "version": "pass"}
    assert ran.json()["passed"] is True
    details = {check["check"]: check["detail"] for check in ran.json()["checks"]}
    assert (details["workspace"], details["version"], details["key_valid"]) == ("Main (ws_1), the default", f"se {__version__}", "account Acme")
    text = se(["doctor"], home=tmp_path, api=healthy(), env=env).out
    assert text.splitlines()[0].split() == ["Check", "Result", "Detail"] and text.endswith("All checks passed\n")
    assert KEY not in text


def test_doctor_says_which_checks_failed_and_exits_1(tmp_path):
    api = healthy()
    api.routes["GET /molt/v1/scenarios"] = error(503, "molt_unavailable", "Molt is down")
    api.routes["GET /autobench/v1/jobs"] = dropped
    env = {"SE_API": API, "SE_KEY": KEY, "SE_WORKSPACE_ID": "ws_9", "PATH": str(tmp_path / "no-git")}
    ran = se(["doctor", "--json"], home=tmp_path, api=api, env=env)
    assert ran.code == 1
    found = statuses(ran)
    assert {name for name, status in found.items() if status == "fail"} == {"service:molt", "service:autobench", "workspace", "git"}
    details = {check["check"]: check["detail"] for check in ran.json()["checks"]}
    assert details["service:molt"] == "answered 503 molt_unavailable: Molt is down"
    assert details["service:autobench"].startswith("no answer (")
    assert "ws_9" in details["workspace"] and "se benchmark import" in details["git"]
    assert se(["doctor"], home=tmp_path, api=api, env=env).out.endswith("Failed: service:molt, service:autobench, workspace, git\n")


def test_doctor_without_a_key_checks_nothing_online_and_a_refused_key_says_to_sign_in(tmp_path):
    api = FakeApi()
    ran = se(["doctor", "--json"], home=tmp_path, api=api, env={"PATH": os.environ["PATH"]})
    assert (ran.code, api.sent) == (1, [])
    assert {name: status for name, status in statuses(ran).items() if status == "fail"} == {"address": "fail", "key": "fail", "key_valid": "fail"}
    refused = FakeApi({"GET /v1/accounts/current": error(401, "invalid_api_key", "the API key is unknown, disabled or expired")})
    ran = se(["doctor", "--json"], home=tmp_path, api=refused, env={"SE_API": API, "SE_KEY": KEY, "PATH": os.environ["PATH"]})
    assert ran.code == 1 and [request.url.path for request in refused.sent] == ["/v1/accounts/current"]
    [valid] = [check for check in ran.json()["checks"] if check["check"] == "key_valid"]
    assert valid["detail"].startswith("answered 401 invalid_api_key: the API key se sent no longer works (it was revoked, disabled or expired): run se login")


def test_doctor_reports_a_config_it_cannot_read_as_a_failed_check(tmp_path):
    config = tmp_path / ".config" / "superevolve" / "config.json"
    config.parent.mkdir(parents=True)
    config.write_text('{"api": 1}')
    ran = se(["doctor", "--json"], home=tmp_path, env={"PATH": os.environ["PATH"]})
    assert ran.code == 1 and statuses(ran)["config"] == "fail"


def test_completion_prints_code_the_shell_runs_for_each_shell(tmp_path):
    for shell, marker in (("bash", "complete "), ("zsh", "compdef"), ("fish", "complete ")):
        ran = se(["completion", shell], home=tmp_path, env={})
        assert ran.code == 0 and marker in ran.out and "_ARGCOMPLETE" in ran.out, shell
    assert se(["completion", "tcsh", "--json"], home=tmp_path, env={}).code == 2


def complete(tmp_path, line: str) -> list[str]:
    """What the code `se completion bash` prints gets back for the words typed so far: it runs se with
    argcomplete's variables set (the completions go to a file instead of descriptor 8)."""
    out = tmp_path / "completions"
    env = {**os.environ, "_ARGCOMPLETE": "1", "_ARGCOMPLETE_SHELL": "bash", "COMP_LINE": line, "COMP_POINT": str(len(line)),
           "_ARGCOMPLETE_IFS": "\n", "_ARGCOMPLETE_STDOUT_FILENAME": str(out), "HOME": str(tmp_path)}
    ran = subprocess.run([sys.executable, "-m", "superevolve"], env=env, capture_output=True, text=True, check=False)
    assert ran.returncode == 0, ran.stderr
    return [word.strip() for word in out.read_text().split("\n")]


def test_completion_answers_from_the_command_tree_and_leaves_hidden_things_out(tmp_path):
    assert complete(tmp_path, "se benchmark au") == ["author"]
    assert complete(tmp_path, "se eval run bench --harness ") == ["claude", "codex", "custom", "dsh", "opencode", "workbuddy"]
    top = complete(tmp_path, "se ")
    assert {"benchmark", "eval", "agent", "plaza", "doctor", "completion"} <= set(top) and "conversations" not in top
    assert "--service" not in complete(tmp_path, "se login --")

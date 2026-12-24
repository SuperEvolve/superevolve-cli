import io
import json
import os
import socket
import stat

import httpx

from se_fake import API, KEY, QUICK_RETRY, FakeApi, error, se, account
from superevolve.cli import main


def test_a_wrong_command_line_is_a_usage_error_as_json(tmp_path):
    ran = se(["--json", "bogus"], home=tmp_path)
    assert (ran.code, ran.out, ran.error()["code"], ran.error()["request_id"]) == (2, "", "usage", None)
    ran = se(["eval", "run", "bench", "-t", "nop", "--driver", "dsh", "--json"], home=tmp_path)
    assert (ran.code, ran.error()["code"]) == (2, "usage")
    ran = se(["--json"], home=tmp_path)
    assert (ran.code, ran.error()["code"]) == (2, "usage")


def test_no_command_shows_the_help(tmp_path):
    ran = se([], home=tmp_path)
    assert (ran.code, ran.err) == (0, "")
    assert ran.out.startswith("Usage: se ") and "\nCommands:\n" in ran.out and "    login " in ran.out


def test_global_flags_go_before_or_after_the_subcommand(tmp_path):
    api = FakeApi({"GET /v1/runtimes": {"runtimes": [{"name": "default", "description": "Python 3.13"}]}})
    before = se(["--json", "runtimes"], home=tmp_path, api=api)
    after = se(["runtimes", "--json"], home=tmp_path, api=api)
    assert before.code == after.code == 0
    assert before.json() == after.json() == {"runtimes": [{"name": "default", "description": "Python 3.13"}]}
    plain = se(["runtimes"], home=tmp_path, api=api)
    assert plain.out == "Runtime  Description\ndefault  Python 3.13\n"
    quiet = se(["runtimes", "-q"], home=tmp_path, api=api)
    assert quiet.out == "default\n"


def test_each_kind_of_failure_has_its_exit_code_and_a_json_error(tmp_path):
    cases = [
        (error(401, "invalid_api_key"), 3, "invalid_api_key"),
        (error(404, "run_not_found"), 4, "run_not_found"),
        (error(402, "insufficient_credits"), 4, "insufficient_credits"),
        (error(503, "engine_unconfigured"), 5, "engine_unconfigured"),
        (httpx.Response(422, text="Unprocessable"), 4, "http_422"),
    ]
    for answer, code, name in cases:
        ran = se(["eval", "status", "evr_1", "--json"], home=tmp_path, api=FakeApi({"GET /v1/eval-runs/{id}": answer}))
        assert (ran.code, ran.out, ran.error()["code"]) == (code, "", name), ran.err
    engine = se(["eval", "status", "evr_1", "--json"], home=tmp_path, api=FakeApi({"GET /v1/eval-runs/{id}": httpx.Response(422, text="Unprocessable")}))
    assert engine.error()["message"] == "HTTP 422: Unprocessable"
    refused = se(["eval", "status", "evr_1", "--json"], home=tmp_path, api=FakeApi({"GET /v1/eval-runs/{id}": error(404, "run_not_found")}))
    assert refused.error()["request_id"] == "req_" + "0" * 32

    def down(request):
        raise httpx.ConnectError("refused")

    ran = se(["eval", "status", "evr_1", "--json"], home=tmp_path, api=FakeApi({"GET /v1/eval-runs/{id}": down}))
    assert (ran.code, ran.error()["code"]) == (5, "connection_failed")


def test_without_an_address_or_a_key_nothing_is_sent(tmp_path):
    api = FakeApi()
    ran = se(["whoami", "--json"], home=tmp_path, api=api, env={})
    assert (ran.code, ran.error()["code"], "SE_API" in ran.error()["message"], api.sent) == (3, "not_configured", True, [])
    ran = se(["whoami", "--json"], home=tmp_path, api=api, env={"SE_API": API})
    assert (ran.code, "SE_KEY" in ran.error()["message"]) == (3, True)


def test_login_checks_the_key_then_writes_a_file_only_its_owner_reads(tmp_path):
    api = FakeApi({"GET /v1/accounts/current": account()})
    ran = se(["login", "--api", "https://eval.test/", "--key", KEY, "--service", "molt=https://molt.test", "--json"], home=tmp_path, api=api, env={})
    assert ran.code == 0, ran.err
    config = tmp_path / ".config" / "superevolve" / "config.json"
    assert stat.S_IMODE(config.stat().st_mode) == 0o600
    assert json.loads(config.read_text()) == {"api": "https://eval.test", "key": KEY, "services": {"molt": "https://molt.test"}}
    assert (api.sent[0].url.host, api.sent[0].headers["authorization"]) == ("eval.test", f"Bearer {KEY}")
    assert KEY not in ran.out and ran.json()["account"]["slug"] == "acme"

    refused = FakeApi({"GET /v1/accounts/current": error(401, "invalid_api_key")})
    config.write_text(json.dumps({"api": "https://eval.test", "key": "old"}))
    ran = se(["login", "--key", "-", "--json"], home=tmp_path, api=refused, env={}, stdin="sk-wrong\n")
    assert (ran.code, ran.error()["code"]) == (3, "invalid_api_key")
    assert json.loads(config.read_text())["key"] == "old"


def test_the_environment_wins_over_the_file_and_the_flag_over_both(tmp_path):
    config = tmp_path / ".config" / "superevolve" / "config.json"
    config.parent.mkdir(parents=True)
    config.write_text(json.dumps({"api": "https://file.test", "key": "sk-file", "kept": "a field se does not know"}))
    api = FakeApi({"GET /v1/accounts/current": account()})
    file_only = se(["whoami", "--json"], home=tmp_path, api=api, env={})
    from_env = se(["whoami", "--json"], home=tmp_path, api=api, env={"SE_API": "https://env.test", "SE_KEY": "sk-env", "SE_EVAL_API": "https://eval.env.test"})
    from_flag = se(["whoami", "--api", "https://flag.test", "--json"], home=tmp_path, api=api, env={"SE_API": "https://env.test", "SE_KEY": "sk-env"})
    assert [(request.url.host, request.headers["authorization"]) for request in api.sent] == [
        ("file.test", "Bearer sk-file"), ("env.test", "Bearer sk-env"), ("flag.test", "Bearer sk-env")]
    assert (file_only.json()["key_from"], from_env.json()["key_from"], from_flag.json()["api_from"]) == (str(config), "SE_KEY", "--api")
    assert from_env.json()["services"] == {"eval": "https://eval.env.test"}
    assert all(secret not in ran.out + ran.err for ran in (file_only, from_env, from_flag) for secret in ("sk-file", "sk-env"))
    human = se(["whoami"], home=tmp_path, api=api, env={})
    assert "Account  Acme\n" in human.out and "acme" not in human.out and "acct_1" not in human.out and "sk-file" not in human.out


def test_a_config_that_cannot_be_read_says_where(tmp_path):
    config = tmp_path / ".config" / "superevolve" / "config.json"
    config.parent.mkdir(parents=True)
    config.write_text('{"api": 1}')
    ran = se(["whoami", "--json"], home=tmp_path, env={})
    assert (ran.code, ran.error()["code"], str(config) in ran.error()["message"]) == (3, "config_invalid", True)
    config.write_text('{"api": "ftp://x"}')
    assert se(["whoami", "--json"], home=tmp_path, env={}).error()["code"] == "config_invalid"
    config.unlink()
    config.mkdir()
    ran = se(["whoami", "--json"], home=tmp_path, env={})
    assert (ran.code, ran.error()["code"], "cannot be read" in ran.error()["message"]) == (3, "config_invalid", True)


def test_a_key_in_an_error_is_never_printed(tmp_path):
    leaky = FakeApi({"GET /v1/eval-runs/{id}": error(400, "invalid_request", f"bad header Authorization: Bearer {KEY} and key {KEY}")})
    for flags in (["--json"], []):
        ran = se(["eval", "status", "evr_1", *flags], home=tmp_path, api=leaky)
        assert KEY not in ran.err and "***" in ran.err


def test_a_wrong_flag_value_is_a_usage_error_and_groups_take_the_global_flags(tmp_path):
    api = FakeApi({"GET /v1/datasets": {"datasets": [], "used_bytes": 0}})
    for argv in (["whoami", "--api", "ftp://x"], ["login", "--key", "k", "--service", "eval=nowhere"], ["eval", "run", "bench", "--limit", "0"],
                 ["eval", "run", "bench", "-n", "-1"], ["evolve", "start", "--scenario", "s", "--concurrency", "99"], ["evolve", "start", "--scenario", "s", "--effort", "fast", "--max-proposals", "0"], ["evolve", "start", "--scenario", "s", "--effort", "fast", "--max-trials", "0"]):
        ran = se([*argv, "--json"], home=tmp_path, api=api)
        assert (ran.code, ran.error()["code"]) == (2, "usage"), argv
    assert api.sent == []
    grouped = se(["benchmark", "--json", "versions"], home=tmp_path, api=api)
    assert (grouped.code, grouped.json()) == (0, {"datasets": [], "used_bytes": 0})


def test_a_socks_proxy_in_the_environment_is_not_a_fault_in_se(tmp_path, monkeypatch):
    # Before socksio came with the SDK, every command ended with cli_bug (exit 70) under
    # ALL_PROXY=socks5://...; with nothing listening at the proxy, it is now no answer (exit 5).
    for name in [name for name in os.environ if name.lower().endswith("_proxy")]:
        monkeypatch.delenv(name)
    with socket.socket() as closed:
        closed.bind(("127.0.0.1", 0))
        port = closed.getsockname()[1]
    monkeypatch.setenv("ALL_PROXY", f"socks5h://127.0.0.1:{port}")
    stderr = io.StringIO()
    code = main(["whoami", "--json"], environ={"SE_API": API, "SE_KEY": KEY}, home=tmp_path, cwd=tmp_path, stdin=io.StringIO(), stdout=io.StringIO(), stderr=stderr,
                retry=QUICK_RETRY)
    assert (code, '"connection_failed"' in stderr.getvalue()) == (5, True), stderr.getvalue()


def test_models_returns_the_same_ids_the_gateway_accepts(tmp_path):
    rows = {"defaults": {"runtime": "default", "dsh_runtime": "dsh-0.2.2"}, "models": [{"id": "ark/lab/one", "provider": "ark", "model": "lab/one", "wires": ["responses", "chat"], "is_default": True}]}
    api = FakeApi({"GET /v1/models": rows})
    assert se(["models", "--json"], home=tmp_path, api=api).json() == rows
    assert se(["models", "-q"], home=tmp_path, api=api).out.split() == ["ark/lab/one"]


def test_environments_lists_the_workspace_refs_and_pinned_versions(tmp_path):
    workspace = "ws_" + "1" * 32
    catalog = {"workspace_id": workspace, "environments": [{
        "ref": "analytics@v1", "description": "Data", "scope": "workspace",
        "python": "3.12.8", "platform": "linux/amd64", "packages": {"pandas": "2.2.3"}, "drivers": ["dsh"],
    }]}
    api = FakeApi({"GET /v1/environments": catalog})
    args = ["environments", "--workspace", workspace]
    assert se(args + ["--json"], home=tmp_path, api=api).json() == catalog
    assert "pandas==2.2.3" in se(args, home=tmp_path, api=api).out
    assert all(request.headers["x-workspace-id"] == workspace for request in api.sent)

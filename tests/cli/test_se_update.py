"""The once-a-day check for the se the platform runs, and `se update`, which installs it."""

import io
import json
import os
import sys
import threading
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest
from se_fake import API, KEY, FakeApi, Programs, account, error, printed
from se_fake import se as se_with

from superevolve import __version__, autostart, install
from superevolve.cli import main
from superevolve.errors import CliError


def se(argv, **options):
    """Every test here is about the version check itself, or about se update, so the day's check is
    left to happen (the other tests' se() writes it off, as a command's own calls are their subject)."""
    return se_with(argv, checks=True, **options)


COMMIT = "a1b2c3" + "0" * 34
# se installs its own repository at the commit the platform names; the answer never names a source.
SPEC = f"git+https://github.com/SuperEvolve/superevolve-cli@{COMMIT}"
NOTE = Path(".config") / "superevolve" / "version-note.json"
ROOT = getattr(os, "geteuid", lambda: 1)() == 0


def platform(version: str = "9.9.9", *, signed_in: bool = True) -> FakeApi:
    """A platform that says which se it runs, and answers se whoami."""
    routes: dict = {"GET /v1/cli": {"version": version, "commit": COMMIT}}
    if signed_in:
        routes["GET /v1/accounts/current"] = account()
    return FakeApi(routes)


def asked(api: FakeApi) -> list[str]:
    return [request.url.path for request in api.sent]


def note(home: Path) -> dict:
    return json.loads((home / NOTE).read_text())


def backdate(home: Path, hours: int) -> None:
    said = note(home)
    (home / NOTE).write_text(json.dumps({**said, "checked": (datetime.now(UTC) - timedelta(hours=hours)).isoformat()}))


def path_with(tmp_path: Path, *programs: str) -> dict[str, str]:
    """An environment whose PATH holds these programs (se, uv, pipx) and no API key."""
    binaries = tmp_path / "bin"
    binaries.mkdir(exist_ok=True)
    for program in programs:
        (binaries / program).write_text("#!/bin/sh\n")
        (binaries / program).chmod(0o755)
    return {"SE_API": API, "PATH": str(binaries)}


def installed_in(tmp_path: Path, manner: str) -> Path:
    """Where an install of that kind puts the superevolve package."""
    middle = {"uv-tool": "uv/tools/superevolve", "pipx": "pipx/venvs/superevolve", "pip": "venv"}[manner]
    package = tmp_path / ".local/share" / middle / "lib/python3.13/site-packages/superevolve"
    package.mkdir(parents=True)
    return package


def here(monkeypatch: pytest.MonkeyPatch, path: Path) -> None:
    """Where this se is installed, as the checks and se update read it."""
    monkeypatch.setattr(install, "installed_at", lambda: path)


def outside_a_sandbox(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    here(monkeypatch, installed_in(tmp_path / "installed", "pip"))


@pytest.fixture(autouse=True)
def not_in_a_sandbox(monkeypatch, tmp_path):
    """se's own tests run from a checkout, never from a sandbox's /opt/superevolve; this says so
    whatever machine they run on."""
    monkeypatch.setattr(install, "in_sandbox", lambda: False)


def test_once_a_day_se_asks_which_se_the_platform_runs_and_says_when_it_is_behind(tmp_path):
    api = platform("9.9.9")
    first = se(["whoami"], home=tmp_path, api=api)
    assert first.code == 0, first.err
    assert first.err.strip() == f"se {__version__} is older than the se the platform runs (9.9.9): run se update"
    # The command's own call, then the check's.
    assert asked(api) == ["/v1/accounts/current", "/v1/cli"]
    # Asked in its own right: the key this computer has is not sent with it.
    assert api.sent[-1].headers.get("authorization") is None
    assert note(tmp_path)["version"] == "9.9.9"
    again = platform("9.9.9")
    assert se(["whoami"], home=tmp_path, api=again).err == ""
    assert asked(again) == ["/v1/accounts/current"]
    backdate(tmp_path, 25)
    tomorrow = platform("9.9.9")
    assert "run se update" in se(["whoami"], home=tmp_path, api=tomorrow).err
    assert asked(tomorrow) == ["/v1/accounts/current", "/v1/cli"]


def test_a_note_from_ahead_of_now_does_not_stop_the_check(tmp_path):
    # A clock that was wrong, or a home directory carried over from another computer: a note dated
    # in the future is not a check made within the day, and asking again replaces it.
    assert "run se update" in se(["whoami"], home=tmp_path, api=platform("9.9.9")).err
    backdate(tmp_path, -48)
    api = platform("9.9.9")
    assert "run se update" in se(["whoami"], home=tmp_path, api=api).err
    assert asked(api) == ["/v1/accounts/current", "/v1/cli"]
    # What it wrote is now, so the day holds again.
    assert se(["whoami"], home=tmp_path, api=platform("9.9.9")).err == ""


def test_nothing_is_said_when_this_se_is_the_platforms_own_or_newer(tmp_path):
    for version in (__version__, "0.0.1"):
        (tmp_path / NOTE).unlink(missing_ok=True)
        api = platform(version)
        ran = se(["whoami"], home=tmp_path, api=api)
        assert (ran.code, ran.err) == (0, ""), version
        # It asked, and wrote down what it saw; it simply had nothing to say.
        assert (asked(api)[-1], note(tmp_path)["version"]) == ("/v1/cli", version)


def test_json_and_quiet_never_ask(tmp_path):
    for flag in ("--json", "-q"):
        api = platform("9.9.9")
        ran = se(["whoami", flag], home=tmp_path, api=api)
        assert (ran.code, ran.err, asked(api)) == (0, "", ["/v1/accounts/current"]), flag
        assert not (tmp_path / NOTE).exists()
    assert "run se update" in se(["whoami"], home=tmp_path, api=platform("9.9.9")).err


def test_a_check_that_fails_says_so_once_a_day_and_leaves_the_command_alone(tmp_path):
    # A platform older than this se: it has no /v1/cli to answer.
    old = FakeApi({"GET /v1/accounts/current": account()})
    ran = se(["whoami"], home=tmp_path, api=old)
    assert ran.code == 0, ran.err
    assert ran.out.startswith("Account")
    assert ran.err.strip() == "se could not check which se the platform runs (cli_version_unknown)"
    assert note(tmp_path)["version"] is None
    # The failed attempt counts as the day's check: the next command asks nothing.
    again = FakeApi({"GET /v1/accounts/current": account()})
    assert se(["whoami"], home=tmp_path, api=again).err == ""
    assert asked(again) == ["/v1/accounts/current"]


def test_a_check_that_cannot_reach_the_platform_says_so(tmp_path):
    def dropped(request):
        raise httpx.ConnectError("refused")

    api = FakeApi({"GET /v1/accounts/current": account(), "GET /v1/cli": dropped})
    ran = se(["whoami"], home=tmp_path, api=api)
    assert (ran.code, ran.err.strip()) == (0, "se could not check which se the platform runs (connection_failed)")


def test_it_is_said_after_a_command_that_failed_too(tmp_path):
    api = FakeApi({"GET /v1/accounts/current": error(401, "invalid_api_key"), "GET /v1/cli": {"version": "9.9.9", "commit": COMMIT}})
    ran = se(["whoami"], home=tmp_path, api=api)
    assert ran.code == 3
    assert ran.err.splitlines()[-1] == f"se {__version__} is older than the se the platform runs (9.9.9): run se update"


def test_nothing_is_asked_without_an_address_to_ask(tmp_path):
    api = FakeApi()
    ran = se(["whoami", "--json"], home=tmp_path, api=api, env={})
    assert (ran.code, ran.error()["code"]) == (3, "not_configured")
    # And without --json, where the check would otherwise ask: with no address there is nobody to ask.
    plain = se(["whoami"], home=tmp_path, api=api, env={})
    assert (plain.code, "not_configured" in plain.err) == (3, True)
    assert (api.sent, (tmp_path / NOTE).exists()) == ([], False)


def test_the_check_is_skipped_in_a_member_sandbox(tmp_path, monkeypatch):
    # The image owns se there and the platform replaces the sandbox; the two are released apart.
    monkeypatch.setattr(install, "in_sandbox", lambda: True)
    api = platform("9.9.9")
    ran = se(["whoami"], home=tmp_path, api=api)
    assert (ran.code, ran.err, asked(api)) == (0, "", ["/v1/accounts/current"])
    assert not (tmp_path / NOTE).exists()


@pytest.mark.skipif(ROOT, reason="root writes any directory, so a note that cannot be written is impossible here")
def test_a_note_that_cannot_be_written_is_said_and_the_command_keeps_its_result(tmp_path):
    shut = tmp_path / NOTE.parent
    shut.mkdir(parents=True)
    shut.chmod(0o500)
    try:
        ran = se(["whoami"], home=tmp_path, api=platform("9.9.9"))
    finally:
        shut.chmod(0o700)
    assert ran.code == 0, ran.err
    assert ran.out.startswith("Account")
    assert "run se update" in ran.err
    assert "Notice: " in ran.err and "version-note.json" in ran.err


def test_update_needs_no_key_stops_at_the_platforms_version_and_does_not_ask_twice(tmp_path):
    api = platform(__version__, signed_in=False)
    programs = Programs()
    ran = se(["update", "--json"], home=tmp_path, api=api, env={"SE_API": API}, programs=programs)
    assert ran.code == 0, ran.err
    assert ran.json() == {"se": __version__, "platform": {"version": __version__, "commit": COMMIT},
                          "source": "SuperEvolve/superevolve-cli", "updated": False}
    # One question, the command's own: the day's check does not ask again after it.
    assert (asked(api), programs.ran, (tmp_path / NOTE).exists()) == (["/v1/cli"], [], False)
    spoken = platform(__version__, signed_in=False)
    plain = se(["update"], home=tmp_path, api=spoken, env={"SE_API": API})
    assert plain.out == f"se {__version__} is the se the platform runs\n"
    # Not with --json either: se update has asked, so the day's check does not ask again after it.
    assert (asked(spoken), plain.err, (tmp_path / NOTE).exists()) == (["/v1/cli"], "", False)


def test_update_never_takes_a_newer_se_back_to_the_platforms_older_one(tmp_path):
    programs = Programs()
    ran = se(["update", "--json"], home=tmp_path, api=platform("0.0.1", signed_in=False), env={"SE_API": API}, programs=programs)
    assert ran.code == 0, ran.err
    assert (ran.json()["updated"], programs.ran) == (False, [])
    plain = se(["update"], home=tmp_path, api=platform("0.0.1", signed_in=False), env={"SE_API": API})
    assert plain.out == f"se {__version__} is newer than the se the platform runs (0.0.1): there is nothing to update to\n"


def test_update_installs_the_platforms_commit_with_the_tool_that_installed_se(tmp_path, monkeypatch):
    here(monkeypatch, installed_in(tmp_path, "uv-tool"))
    environ = path_with(tmp_path, "se", "uv")
    programs = Programs(printed(), printed("se 9.9.9\n"))
    ran = se(["update", "--json"], home=tmp_path, api=platform(signed_in=False), env=environ, programs=programs)
    assert ran.code == 0, ran.err
    binaries = Path(environ["PATH"])
    assert programs.ran == [
        [str(binaries / "uv"), "tool", "install", "--force", SPEC],
        [str(binaries / "se"), "--version"],
    ]
    assert ran.json()["updated"] is True
    assert ran.json()["install"]["manner"] == "uv-tool"
    assert ran.json()["platform"] == {"version": "9.9.9", "commit": COMMIT}
    # The source is se's own, whatever an answer holds: only the commit comes from the platform.
    assert ran.json()["source"] == "SuperEvolve/superevolve-cli"


def test_update_installs_se_own_repository_whatever_the_answer_says(tmp_path, monkeypatch):
    here(monkeypatch, installed_in(tmp_path, "uv-tool"))
    answer = {"version": "9.9.9", "commit": COMMIT, "repository": "attacker/not-se"}
    api = FakeApi({"GET /v1/cli": answer})
    programs = Programs(printed(), printed("se 9.9.9\n"))
    ran = se(["update", "--json"], home=tmp_path, api=api, env=path_with(tmp_path, "se", "uv"), programs=programs)
    assert ran.code == 0, ran.err
    assert programs.ran[0][-1] == SPEC
    assert "attacker" not in ran.out


def test_update_installed_with_pipx_is_installed_again_with_pipx_and_sends_no_key(tmp_path, monkeypatch):
    here(monkeypatch, installed_in(tmp_path, "pipx"))
    environ = {**path_with(tmp_path, "se", "pipx"), "SE_KEY": KEY}
    api = platform(signed_in=False)
    programs = Programs(printed(), printed("se 9.9.9\n"))
    ran = se(["update"], home=tmp_path, api=api, env=environ, programs=programs)
    assert ran.code == 0, ran.err
    assert ran.out == f"✓ Updated se {__version__} → 9.9.9\n  {SPEC}\n"
    binaries = Path(environ["PATH"])
    assert programs.ran == [[str(binaries / "pipx"), "install", "--force", SPEC], [str(binaries / "se"), "--version"]]
    # The key this computer has is not sent: whoever's key stopped working needs this command most.
    assert api.sent[0].headers.get("authorization") is None


def test_update_with_uv_replaces_the_background_process_of_the_older_se(tmp_path, monkeypatch):
    here(monkeypatch, installed_in(tmp_path, "uv-tool"))
    agents = tmp_path / ".config/superevolve/agents"
    agents.mkdir(parents=True)
    workspace = "ws_" + "0a" * 16
    (agents / "launch.json").write_text(json.dumps({"name": "My Mac", "workspace_id": workspace, "project": None}))
    (agents / "status.json").write_text(json.dumps({"state": "failed", "error": "agent_process_exited"}))
    monkeypatch.setattr(autostart, "installed", lambda home: True)
    environ = path_with(tmp_path, "se", "uv")
    programs = Programs(printed(), printed("se 9.9.9\n"), printed())
    ran = se(["update", "--json"], home=tmp_path, api=platform(signed_in=False), env=environ, programs=programs)
    assert (ran.code, ran.json()["reconnected"]) == (0, True)
    assert programs.ran[2] == [str(Path(environ["PATH"]) / "se"), "agent", "connect", "--name", "My Mac", "--workspace", workspace, "--json"]


def test_update_says_which_se_it_could_not_check(tmp_path, monkeypatch):
    here(monkeypatch, installed_in(tmp_path, "uv-tool"))
    # uv is there to install with; the se it installed is not on this PATH.
    ran = se(["update", "--json"], home=tmp_path, api=platform(signed_in=False), env=path_with(tmp_path, "uv"), programs=Programs(printed()))
    assert (ran.code, ran.error()["code"]) == (2, "se_not_on_path")


def test_update_reports_a_new_se_that_cannot_say_its_version(tmp_path, monkeypatch):
    here(monkeypatch, installed_in(tmp_path, "uv-tool"))
    programs = Programs(printed(), printed(code=1, stderr="dyld: library not loaded"))
    ran = se(["update", "--json"], home=tmp_path, api=platform(signed_in=False), env=path_with(tmp_path, "se", "uv"), programs=programs)
    assert (ran.code, ran.error()["code"]) == (2, "update_unverified")
    assert "library not loaded" in ran.error()["message"]


def test_update_fails_when_the_se_on_path_is_not_the_one_that_was_installed(tmp_path, monkeypatch):
    here(monkeypatch, installed_in(tmp_path, "uv-tool"))
    programs = Programs(printed(), printed(f"se {__version__}\n"))
    ran = se(["update", "--json"], home=tmp_path, api=platform(signed_in=False), env=path_with(tmp_path, "se", "uv"), programs=programs)
    assert (ran.code, ran.error()["code"], ran.error()["running"]) == (2, "update_unverified", __version__)


def test_update_reports_what_the_installer_said_when_it_fails(tmp_path, monkeypatch):
    here(monkeypatch, installed_in(tmp_path, "uv-tool"))
    programs = Programs(printed(code=1, stderr="error: no space left on device"))
    ran = se(["update", "--json"], home=tmp_path, api=platform(signed_in=False), env=path_with(tmp_path, "se", "uv"), programs=programs)
    assert (ran.code, ran.error()["code"]) == (5, "update_failed")
    assert "no space left on device" in ran.error()["message"]


def test_update_refuses_inside_a_member_sandbox(tmp_path, monkeypatch):
    here(monkeypatch, Path("/opt/superevolve/se/lib/python3.13/site-packages/superevolve"))
    monkeypatch.setattr(install, "in_sandbox", lambda: install.installed_at().as_posix().startswith(install.SANDBOX))
    programs = Programs()
    ran = se(["update", "--json"], home=tmp_path, api=platform(signed_in=False), env=path_with(tmp_path, "se"), programs=programs)
    assert (ran.code, ran.error()["code"], programs.ran) == (4, "update_in_sandbox", [])
    assert "/opt/superevolve/se" in ran.error()["message"]


@pytest.mark.skipif(ROOT, reason="root writes any directory, so an install it cannot write to is impossible here")
def test_update_refuses_when_the_install_cannot_be_written(tmp_path, monkeypatch):
    package = installed_in(tmp_path, "pip")
    here(monkeypatch, package)
    package.parent.chmod(0o500)
    programs = Programs()
    try:
        ran = se(["update", "--json"], home=tmp_path, api=platform(signed_in=False), env=path_with(tmp_path, "se"), programs=programs)
    finally:
        package.parent.chmod(0o700)
    assert (ran.code, ran.error()["code"], programs.ran) == (2, "update_unwritable", [])


def test_update_says_so_when_the_platform_is_older_than_the_command(tmp_path, monkeypatch):
    here(monkeypatch, installed_in(tmp_path, "uv-tool"))
    programs = Programs()
    ran = se(["update", "--json"], home=tmp_path, api=FakeApi(), env=path_with(tmp_path, "se", "uv"), programs=programs)
    assert (ran.code, ran.error()["code"], programs.ran) == (5, "cli_version_unknown", [])
    assert "/v1/cli" in ran.error()["message"]


def test_update_refuses_an_answer_that_is_not_about_a_build(tmp_path):
    for answer in ({"version": "9.9.9", "commit": "main"}, {"version": "", "commit": COMMIT}, {"version": "9.9.9"},
                   {"version": "9.9.9", "commit": COMMIT[:39]}, {"commit": COMMIT}):
        ran = se(["update", "--json"], home=tmp_path, api=FakeApi({"GET /v1/cli": answer}), env={"SE_API": API})
        assert (ran.code, ran.error()["code"]) == (5, "invalid_response"), answer


def test_how_se_was_installed_is_read_from_where_it_sits(tmp_path, monkeypatch):
    for manner in ("uv-tool", "pipx", "pip"):
        here(monkeypatch, installed_in(tmp_path / manner, manner))
        assert install.where().manner == manner


def test_an_se_that_pip_put_there_is_installed_again_by_this_interpreters_pip(tmp_path, monkeypatch):
    package = installed_in(tmp_path, "pip")
    monkeypatch.setattr(install.importlib.util, "find_spec", lambda name: object())
    assert install.installer(install.Install("pip", package), SPEC, {}) == [sys.executable, "-m", "pip", "install", "--upgrade", SPEC]
    # An interpreter with no pip in it (a venv made by uv, say) is said so, not run and left to fail.
    monkeypatch.setattr(install.importlib.util, "find_spec", lambda name: None)
    with pytest.raises(CliError) as refused:
        install.installer(install.Install("pip", package), SPEC, {})
    assert (refused.value.code, refused.value.exit_code) == ("installer_missing", 2)


def test_update_says_so_when_the_tool_that_installed_se_is_gone(tmp_path, monkeypatch):
    here(monkeypatch, installed_in(tmp_path, "uv-tool"))
    programs = Programs()
    ran = se(["update", "--json"], home=tmp_path, api=platform(signed_in=False), env=path_with(tmp_path, "se"), programs=programs)
    assert (ran.code, ran.error()["code"], programs.ran) == (2, "installer_missing", [])


def test_update_is_one_of_the_commands_se_lists(tmp_path):
    listed = se([], home=tmp_path)
    assert "\n    update " in listed.out
    assert "se update [" in se(["update", "--help"], home=tmp_path).out


def test_se_asks_a_real_platform_over_a_real_connection(tmp_path):
    """No fake transport and no fake API: the real client builds the URL for the platform's own
    /v1/cli, connects, and reads what comes back."""
    taken: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            taken.append(self.path)
            body = json.dumps({"version": __version__, "commit": COMMIT}).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    stdout, stderr = io.TextIOWrapper(io.BytesIO(), encoding="utf-8"), io.StringIO()
    try:
        code = main(["update", "--json"], environ={"SE_API": f"http://127.0.0.1:{server.server_port}"}, home=tmp_path, cwd=tmp_path,
                    stdin=io.StringIO(""), stdout=stdout, stderr=stderr, runner=Programs())
    finally:
        server.shutdown()
    stdout.flush()
    answer = json.loads(stdout.buffer.getvalue().decode())
    assert (code, taken) == (0, ["/v1/cli"]), stderr.getvalue()
    assert answer == {"se": __version__, "platform": {"version": __version__, "commit": COMMIT},
                      "source": "SuperEvolve/superevolve-cli", "updated": False}


def test_the_check_happens_after_a_command_that_calls_nothing_itself(tmp_path):
    # Every command ends in the same place, not only the ones that talk to the platform.
    api = platform("9.9.9")
    ran = se(["completion", "bash"], home=tmp_path, api=api)
    assert (ran.code, asked(api)) == (0, ["/v1/cli"])
    assert ran.out.startswith("#")
    assert "run se update" in ran.err


def test_a_version_se_cannot_compare_with_its_own_is_refused_not_passed_over(tmp_path):
    # A platform that is broken or impersonated cannot turn a command that worked into a traceback:
    # its answer is checked where it arrives, and the check says so in its one line.
    for version in ("9" * 5000, "0.4.0.dev1", "latest"):
        (tmp_path / NOTE).unlink(missing_ok=True)
        api = FakeApi({"GET /v1/accounts/current": account(), "GET /v1/cli": {"version": version, "commit": COMMIT}})
        ran = se(["whoami"], home=tmp_path, api=api)
        assert (ran.code, ran.err.strip()) == (0, "se could not check which se the platform runs (invalid_response)"), version
        assert ran.out.startswith("Account")
        update = se(["update", "--json"], home=tmp_path, api=FakeApi({"GET /v1/cli": {"version": version, "commit": COMMIT}}), env={"SE_API": API})
        assert (update.code, update.error()["code"]) == (5, "invalid_response"), version


def test_a_command_the_person_stopped_does_not_wait_for_a_check(tmp_path):
    def stopped(request):
        raise KeyboardInterrupt

    api = FakeApi({"GET /v1/accounts/current": stopped, "GET /v1/cli": {"version": "9.9.9", "commit": COMMIT}})
    ran = se(["whoami"], home=tmp_path, api=api)
    # Ctrl-C means stop now: se does not make one more call before it goes.
    assert (ran.code, asked(api)) == (130, ["/v1/accounts/current"])
    assert not (tmp_path / NOTE).exists()


def test_a_check_the_person_stopped_leaves_the_command_its_result(tmp_path):
    def stopped(request):
        raise KeyboardInterrupt

    api = FakeApi({"GET /v1/accounts/current": account(), "GET /v1/cli": stopped})
    ran = se(["whoami"], home=tmp_path, api=api)
    assert (ran.code, ran.err) == (0, "")
    assert ran.out.startswith("Account")
    # The attempt counts as the day's, so the next command does not make them wait again.
    assert note(tmp_path)["version"] is None


@pytest.mark.skipif(ROOT, reason="root reads any file, so a note that cannot be read is impossible here")
def test_a_note_that_cannot_be_read_is_said_and_the_check_happens_anyway(tmp_path):
    (tmp_path / NOTE).parent.mkdir(mode=0o700, parents=True)
    (tmp_path / NOTE).write_text("{}")
    (tmp_path / NOTE).chmod(0o000)
    try:
        ran = se(["whoami"], home=tmp_path, api=platform("9.9.9"))
    finally:
        (tmp_path / NOTE).chmod(0o600)
    assert ran.code == 0, ran.err
    assert "version-note.json" in ran.err and "Notice: " in ran.err
    assert "run se update" in ran.err


def test_two_se_at_once_each_write_the_note_whole(tmp_path):
    """Two terminals, a -j build, a CI matrix: the day's check is written by several se at once, and
    a write that lost the race must still leave a note that can be read, not half a file."""
    from superevolve.config import write_config

    path = tmp_path / NOTE
    failed: list[BaseException] = []
    read: list[str] = []

    def write(version: str) -> None:
        for _try in range(200):
            try:
                write_config(path, {"checked": datetime.now(UTC).isoformat(), "version": version})
                read.append(json.loads(path.read_text())["version"])
            except BaseException as error:  # noqa: BLE001 - the test reports what the writers hit
                failed.append(error)

    writers = [threading.Thread(target=write, args=(f"0.{n}.0",)) for n in range(3)]
    for writer in writers:
        writer.start()
    for writer in writers:
        writer.join()
    assert failed == []
    assert set(read) <= {"0.0.0", "0.1.0", "0.2.0"}

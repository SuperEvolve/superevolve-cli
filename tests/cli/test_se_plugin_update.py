"""The binary release: se agent setup, which puts it into the agents, and se update, which replaces it."""

import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

import httpx
import pytest
from se_fake import API, FakeApi, Programs, printed, se

from superevolve import __version__, autostart, install, local_agents, plugin

COMMIT = "a1b2c3" + "0" * 34
SKILLS = ("se-cli", "superevolve-eval")
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the program and its link are laid out for macOS and Linux here")


def release_files(version: str) -> dict[str, str]:
    return {"plugin.json": "{}", ".claude-plugin/marketplace.json": "{}", "bin/se": f"#!/bin/sh\necho 'se {version}'\n",
            **{f"skills/{name}/SKILL.md": f"---\nname: {name}\n---\n{version}\n" for name in SKILLS}}


def unpacked(directory: Path, version: str = __version__) -> Path:
    for name, text in release_files(version).items():
        (directory / name).parent.mkdir(parents=True, exist_ok=True)
        (directory / name).write_text(text)
    (directory / "bin/se").chmod(0o755)
    return directory


def packed(version: str, extra: dict[str, str] | None = None) -> tuple[str, bytes]:
    name, archive_name = plugin.release(version)
    body = io.BytesIO()
    with tarfile.open(fileobj=body, mode="w:gz") as tar:
        for path, text in {**release_files(version), **(extra or {})}.items():
            info = tarfile.TarInfo(f"{name}/{path}")
            info.size, info.mode = len(text.encode()), 0o755
            tar.addfile(info, io.BytesIO(text.encode()))
    return archive_name, body.getvalue()


@pytest.fixture(autouse=True)
def binary(tmp_path, monkeypatch):
    """This se is the binary release, unpacked where the installer puts it, on a computer with no apps."""
    home = tmp_path / "home"
    root = unpacked(plugin.base(home, {}) / plugin.release(__version__)[0])
    monkeypatch.setattr(plugin, "root", lambda: root)
    monkeypatch.setattr(install, "in_sandbox", lambda: False)
    monkeypatch.setattr(local_agents, "APPLICATIONS", tmp_path / "Applications")
    return root


def programs_in(tmp_path: Path, *names: str) -> dict[str, str]:
    folder = tmp_path / "bin"
    folder.mkdir(exist_ok=True)
    for name in names:
        (folder / name).write_text("#!/bin/sh\n")
        (folder / name).chmod(0o755)
    return {"SE_API": API, "PATH": str(folder)}


def test_setup_puts_the_plugin_in_every_agent_that_takes_one_and_the_skills_in_the_rest(tmp_path, binary):
    home = tmp_path / "home"
    (home / ".cursor").mkdir()
    env = programs_in(tmp_path, "claude", "codex")
    # Codex has an older version's marketplace, which gives way.
    programs = Programs(printed(), printed(), printed(), printed(code=1, stderr="already added from a different source"), printed(), printed(), printed())
    ran = se(["agent", "setup", "--json"], home=home, env=env, cwd=tmp_path, programs=programs)
    assert ran.code == 0, ran.err
    claude, codex = str(tmp_path / "bin/claude"), str(tmp_path / "bin/codex")
    assert programs.ran == [
        [claude, "plugin", "marketplace", "add", str(binary)], [claude, "plugin", "install", "se@superevolve"], [claude, "plugin", "update", "se@superevolve"],
        [codex, "plugin", "marketplace", "add", str(binary)], [codex, "plugin", "marketplace", "remove", "superevolve"],
        [codex, "plugin", "marketplace", "add", str(binary)], [codex, "plugin", "add", "se@superevolve"],
    ]
    assert [(item["kind"], item["plugin"], item["error"]) for item in ran.json()["agents"]] == [
        ("claude-code", True, None), ("codex", True, None), ("cursor", False, None)]
    assert sorted(path.name for path in (home / ".cursor/skills").iterdir()) == [".superevolve-skills.json", *SKILLS]
    # The se a terminal finds is this one.
    assert (home / ".local/bin/se").resolve() == (binary / "bin/se").resolve()
    # And again: nothing refuses what is there already.
    assert se(["agent", "setup"], home=home, env=env, cwd=tmp_path, programs=Programs(*[printed()] * 5)).code == 0


def test_setup_lists_the_agents_that_have_it_and_says_why_another_does_not(tmp_path):
    env = programs_in(tmp_path, "claude", "codex")
    broken = Programs(printed(), printed(), printed(), printed(code=1), printed(), printed(code=1, stderr="config.toml is broken"))
    ran = se(["agent", "setup"], home=tmp_path / "home", env=env, cwd=tmp_path, programs=broken)
    assert ran.out.startswith("✓ se is in 1 agent\n    Claude Code\n✗ Codex did not take it: config.toml is broken\n")
    assert ran.out.endswith("Start a new session in your agents to use its skills.\n")


def test_setup_removes_only_what_an_older_se_put_beside_the_plugin(tmp_path):
    home = tmp_path / "home"
    for directory in (home / ".claude/skills", home / ".agents/skills"):
        for name in ("superevolve", "mine"):
            (directory / name).mkdir(parents=True)
            (directory / name / "SKILL.md").write_text(name)
        (directory / ".superevolve-skills.json").write_text(json.dumps({"skills": ["superevolve"], "channel": "prod"}))
    env = programs_in(tmp_path, "claude", "codex")
    # While an agent is still without the new one, what it has stays.
    broken = Programs(printed(), printed(), printed(), printed(code=1), printed(), printed(code=1, stderr="config.toml is broken"))
    ran = se(["agent", "setup", "--json"], home=home, env=env, cwd=tmp_path, programs=broken)
    assert (ran.code, ran.json()["removed"], ran.json()["agents"][1]["error"]) == (0, {}, "config.toml is broken")
    assert (home / ".agents/skills/superevolve").is_dir()
    ran = se(["agent", "setup", "--json"], home=home, env=env, cwd=tmp_path, programs=Programs(*[printed()] * 5))
    assert ran.json()["removed"] == {str(home / name): ["superevolve"] for name in (".claude/skills", ".agents/skills")}
    for directory in (home / ".claude/skills", home / ".agents/skills"):
        assert [path.name for path in directory.iterdir()] == ["mine"]


def test_setup_leaves_another_se_on_path_and_a_skill_of_the_persons_own(tmp_path):
    home = tmp_path / "home"
    (home / ".cursor/skills/se-cli").mkdir(parents=True)
    (home / ".cursor/skills/se-cli/SKILL.md").write_text("my own")
    other = tmp_path / "uv/se"
    other.parent.mkdir()
    other.write_text("")
    (home / ".local/bin").mkdir(parents=True)
    (home / ".local/bin/se").symlink_to(other)
    ran = se(["agent", "setup", "--json"], home=home, env=programs_in(tmp_path), cwd=tmp_path)
    # No agent took it, so it failed; what was there is as it was.
    assert (ran.code, ran.json()["on_path"]) == (1, None)
    assert (home / ".cursor/skills/se-cli/SKILL.md").read_text() == "my own"
    assert (home / ".local/bin/se").resolve() == other.resolve()


def test_setup_moves_its_own_link_in_a_home_behind_a_symbolic_link(tmp_path, binary, monkeypatch):
    # The program knows its real path; the home is what the environment says.
    old = unpacked(binary.parent / plugin.release("0.0.1")[0], "0.0.1")
    link = tmp_path / "home/.local/bin/se"
    link.parent.mkdir(parents=True)
    link.symlink_to((old / "bin/se").resolve())
    (tmp_path / "alias").symlink_to(tmp_path / "home")
    monkeypatch.setattr(plugin, "root", lambda: binary.resolve())
    ran = se(["agent", "setup", "--json"], home=tmp_path / "alias", env=programs_in(tmp_path), cwd=tmp_path)
    assert ran.json()["on_path"] is not None
    assert link.resolve() == (binary / "bin/se").resolve()


def test_setup_needs_the_plugin_package(tmp_path, monkeypatch):
    for root in (None, unpacked(tmp_path / "claude/plugins/cache/superevolve/se/1")):
        monkeypatch.setattr(plugin, "root", lambda root=root: root)
        ran = se(["agent", "setup", "--json"], home=tmp_path / "home", env={}, cwd=tmp_path)
        assert (ran.code, ran.error()["code"]) == (4, "setup_needs_plugin")


def releases(version: str = "9.9.9", said: str | None = None, body: bytes | None = None) -> FakeApi:
    archive, made = packed(version)
    body = made if body is None else body
    where = f"GET /SuperEvolve/superevolve-cli/releases/download/v{version}/{archive}"
    return FakeApi({"GET /v1/cli": {"version": version, "commit": COMMIT},
                    where + ".sha256": httpx.Response(200, text=f"{said or hashlib.sha256(body).hexdigest()}  {archive}\n"),
                    where: httpx.Response(200, content=body)})


def setup_said(*agents: dict) -> object:
    return printed(json.dumps({"agents": list(agents)}))


def test_update_downloads_the_release_checks_it_and_hands_over_to_it(tmp_path, binary):
    home, api = tmp_path / "home", releases()
    programs = Programs(printed("se 9.9.9\n"), setup_said({"label": "Codex", "error": None}))
    ran = se(["update", "--json"], home=home, api=api, env=programs_in(tmp_path), cwd=tmp_path, programs=programs)
    assert ran.code == 0, ran.err
    new = plugin.base(home, {}) / plugin.release("9.9.9")[0]
    assert programs.ran == [[str(new / "bin/se"), "--version"], [str(new / "bin/se"), "agent", "setup", "--installed", "--json"]]
    assert (ran.json()["install"]["manner"], ran.json()["reconnected"]) == ("binary", None)
    # The version that ran is whole beside it, and nothing of the download is left.
    assert (binary / "bin/se").is_file()
    assert sorted(path.name for path in new.parent.iterdir()) == sorted([binary.name, new.name])
    # GitHub is told nothing about the person.
    assert all(request.headers.get("authorization") is None for request in api.sent)
    # Run again (the agents had not taken it, say), it does not download again.
    before = len(api.sent)
    assert se(["update"], home=home, api=api, env=programs_in(tmp_path), cwd=tmp_path, programs=Programs(printed("se 9.9.9\n"), setup_said())).code == 0
    assert len(api.sent) == before + 1


def test_update_installs_nothing_it_could_not_check(tmp_path, binary):
    escape = io.BytesIO()
    with tarfile.open(fileobj=escape, mode="w:gz") as tar:
        tar.addfile(tarfile.TarInfo("../../outside"))
    missing = FakeApi({"GET /v1/cli": {"version": "9.9.9", "commit": COMMIT}})
    for api, expected in ((releases(said="0" * 64), (6, "digest_mismatch")), (missing, (5, "update_failed")),
                          (releases(body=b"not an archive"), (5, "update_failed")), (releases(body=escape.getvalue()), (5, "update_failed"))):
        ran = se(["update", "--json"], home=tmp_path / "home", api=api, env=programs_in(tmp_path), cwd=tmp_path, programs=Programs())
        assert (ran.code, ran.error()["code"]) == expected
        assert [path.name for path in binary.parent.iterdir()] == [binary.name]


def test_update_takes_the_release_from_whichever_place_has_it(tmp_path, monkeypatch):
    github = releases()
    mirrored = {route.replace("/SuperEvolve/superevolve-cli/releases/download/", "/se/"): answer for route, answer in github.routes.items()}
    broken = {**github.routes, **{route: httpx.Response(503) for route in github.routes if route.endswith((".gz", ".zip"))}}
    tampered = {**releases(said="0" * 64).routes, **mirrored}
    for number, routes in enumerate((mirrored, {**broken, **mirrored}, tampered, {**mirrored, **github.routes})):
        home = tmp_path / str(number)
        api = FakeApi(routes)
        ran = se(["update", "--json"], home=home, api=api, env=programs_in(tmp_path), cwd=tmp_path, programs=Programs(printed("se 9.9.9\n"), setup_said()))
        assert ran.code == 0, ran.err
        assert (plugin.base(home, {}) / plugin.release("9.9.9")[0] / "bin/se").is_file()
        assert {request.url.host for request in api.sent} >= {"github.com", "superevolve-releases.tos-cn-beijing.volces.com"}
    # The one that answers sooner is the one downloaded from.
    times = {"github.com": 2.0, "superevolve-releases.tos-cn-beijing.volces.com": 1.0}

    async def timed(client, url):
        return times[httpx.URL(url).host]

    monkeypatch.setattr(plugin, "_time", timed)
    for sooner in list(times):
        times.update({host: 1.0 if host == sooner else 2.0 for host in times})
        api = FakeApi({**mirrored, **github.routes})
        assert se(["update"], home=tmp_path / sooner, api=api, env=programs_in(tmp_path), cwd=tmp_path, programs=Programs(printed("se 9.9.9\n"), setup_said())).code == 0
        assert {request.url.host for request in api.sent[1:]} == {sooner}


def test_update_has_the_new_se_keep_the_agents_online(tmp_path, monkeypatch):
    home = tmp_path / "home"
    agents = home / ".config/superevolve/agents"
    agents.mkdir(parents=True)
    workspace = "ws_" + "0a" * 16
    launch = {"name": "My Mac", "workspace_id": workspace, "project": None}
    (agents / "launch.json").write_text(json.dumps(launch))
    (agents / "status.json").write_text(json.dumps({"state": "failed", "error": "agent_process_exited"}))
    exe = str(plugin.base(home, {}) / plugin.release("9.9.9")[0] / "bin/se")
    monkeypatch.setattr(autostart, "installed", lambda home: False)

    def update(*answers):
        programs = Programs(printed("se 9.9.9\n"), setup_said(), *answers)
        ran = se(["update", "--json"], home=home, api=releases(), env=programs_in(tmp_path), cwd=tmp_path, programs=programs)
        assert ran.code == 0, ran.err
        return programs.ran[2:], ran.json()["reconnected"]

    connect = [exe, "agent", "connect", "--name", "My Mac", "--workspace", workspace, "--json", "--no-autostart"]
    assert update(printed()) == ([connect], True)
    # The update itself is done; that the older one still runs is said.
    assert update(printed(code=3)) == ([connect], False)
    # A project's skills are reported from its directory, which se is not in now.
    (agents / "launch.json").write_text(json.dumps({**launch, "project": "/work"}))
    assert update() == ([], False)
    # Disconnected, it stays so.
    (agents / "status.json").write_text(json.dumps({"state": "stopped"}))
    assert update() == ([], None)


def test_the_plugin_the_platform_chose_for_a_sandbox_is_not_updated_from_inside(tmp_path, monkeypatch):
    monkeypatch.undo()
    for path in ("/opt/superevolve/se/x", "/var/cache/superevolve/plugins/0/bin/_internal/superevolve", "/mnt/se-plugins/0/bin/_internal/superevolve"):
        monkeypatch.setattr(install, "installed_at", lambda path=path: Path(path))
        assert install.in_sandbox()
        ran = se(["update", "--json"], home=tmp_path, api=releases(), env={"SE_API": API}, cwd=tmp_path, programs=Programs())
        assert (ran.code, ran.error()["code"]) == (4, "update_in_sandbox")


def test_an_update_leaves_out_the_agents_se_is_not_in(tmp_path, binary):
    home = tmp_path / "home"
    (home / ".codex").mkdir()
    (home / ".codex/config.toml").write_text('[plugins."se@superevolve"]\nenabled = true\n')
    (home / ".cursor").mkdir()
    ran = se(["agent", "setup", "--installed", "--json"], home=home, env=programs_in(tmp_path, "claude", "codex"), cwd=tmp_path, programs=Programs(printed(), printed()))
    assert [item["kind"] for item in ran.json()["agents"]] == ["codex"]
    assert not (home / ".cursor/skills").exists()

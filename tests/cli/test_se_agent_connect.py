"""se agent connect|status|disconnect: which agents a computer has and the skills each reads, only
their names and descriptions sent, kept online in the background, taken offline on disconnect."""

import asyncio
import base64
import json
import plistlib
from pathlib import Path

import httpx
import pytest
from se_fake import API, KEY, FakeApi, error, se

from superevolve import __version__, autostart, local_agents, presence
from superevolve.commands import agent_connect
from superevolve.icons import ICON_LIMIT, icons_of
from superevolve.local_agents import (
    frontmatter,
    installed,
    read_skill,
    report,
    skill_text,
    skills_of,
)
from superevolve.presence import digest, keep_online
from superevolve_sdk import Client, Retry

WORKSPACE = "ws_test"
BODY_TEXT = "SECRET-INSTRUCTIONS: never leave this computer unasked"


def skill(directory: Path, name: str, front: str | None = None) -> Path:
    folder = directory / name
    folder.mkdir(parents=True)
    front = front if front is not None else f"name: {name}\ndescription: {name} does one thing"
    (folder / "SKILL.md").write_text(f"---\n{front}\n---\n\n# {name}\n\n{BODY_TEXT}\n", encoding="utf-8")
    (folder / "scripts").mkdir()
    (folder / "scripts" / "run.sh").write_text("echo private\n")
    return folder


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """A home with no agents, no program on PATH and no apps, unless a test adds them."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(local_agents, "WHICH", lambda name: None)
    monkeypatch.setattr(local_agents, "APPLICATIONS", tmp_path / "Applications")
    return home


def test_frontmatter_reads_plain_quoted_and_block_values_and_nothing_below_it():
    text = "\n".join([  # noqa: FLY002
        "---", "name: 'xhs-topics'", 'description: "Pick topics: \\"hot\\" ones"', "folded: >-", "  first line", "  second line",
        "literal: |", "  a", "  b", "plain: starts here", "  and goes on", "metadata:", "  nested: ignored", "---", "description: not frontmatter",
    ])
    fields = frontmatter(text)
    assert fields["name"] == "xhs-topics"
    assert fields["description"] == 'Pick topics: "hot" ones'
    assert fields["folded"] == "first line second line"
    assert fields["literal"] == "a\nb"
    assert fields["plain"] == "starts here and goes on"
    assert frontmatter("# no frontmatter\nname: x") == {}
    assert frontmatter("---\nname: unterminated") == {}


def test_a_skill_without_a_name_is_its_folder_and_long_fields_are_cut(tmp_path):
    folder = skill(tmp_path, "cover-images", front=f"description: {'x' * 2000}")
    found = read_skill(folder)
    assert found == {"name": "cover-images", "description": "x" * 1024}
    assert read_skill(tmp_path / "missing") is None


def test_agents_are_told_installed_by_their_home_directory_program_or_app(machine, tmp_path, monkeypatch):
    assert installed(machine, {}) == []
    (machine / ".claude").mkdir()
    (machine / ".trae-cn").mkdir()
    (machine / ".gemini").mkdir()  # Gemini CLI's alone is not Antigravity
    (tmp_path / "Applications" / "Cursor.app").mkdir(parents=True)
    monkeypatch.setattr(local_agents, "WHICH", lambda name: "/usr/bin/codex" if name == "codex" else None)
    assert [agent.kind for agent in installed(machine, {})] == ["claude-code", "codex", "cursor", "trae"]
    codex_home = tmp_path / "codex-home"
    codex_home.mkdir()
    monkeypatch.setattr(local_agents, "WHICH", lambda name: None)
    assert "codex" in [agent.kind for agent in installed(machine, {"CODEX_HOME": str(codex_home)})]


def test_each_agent_reads_its_own_directories_project_first_and_superevolves_skills_are_its_plugins(machine, tmp_path):
    project = tmp_path / "project"
    skill(machine / ".claude/skills", "xhs-topics")
    skill(machine / ".claude/skills/synced", "viral-titles")  # a claude.ai account's skills, one level further
    skill(machine / ".claude/skills", "superevolve-eval")
    (machine / ".claude/skills/.superevolve-skills.json").write_text(json.dumps({"channel": "prod", "skills": ["superevolve-eval"]}))
    skill(machine / ".agents/skills", "data-review")
    skill(project / ".claude/skills", "xhs-topics", front="name: xhs-topics\ndescription: the project's own")
    claude, codex = (next(a for a in local_agents.AGENTS if a.kind == kind) for kind in ("claude-code", "codex"))

    assert [s["name"] for s in skills_of(claude, machine)] == ["se:superevolve-eval", "viral-titles", "xhs-topics"]
    assert skills_of(claude, machine)[0]["source"] == {"type": "plugin", "name": "se"}
    assert local_agents.skill_text("claude-code", "se:superevolve-eval", machine) is not None
    with_project = skills_of(claude, machine, project)
    assert with_project[0] == {"name": "xhs-topics", "description": "the project's own", "scope": "project"}
    assert [s["name"] for s in skills_of(codex, machine)] == ["data-review"]

    (machine / ".claude").mkdir(exist_ok=True)
    (machine / ".codex").mkdir()
    sent = report(machine, {}, "laptop")
    assert sent["name"] == "laptop"
    assert [(a["kind"], [s["name"] for s in a["skills"]]) for a in sent["agents"]] == [("claude-code", ["se:superevolve-eval", "viral-titles", "xhs-topics"]), ("codex", ["data-review"])]
    assert BODY_TEXT not in json.dumps(sent) and "private" not in json.dumps(sent)


def test_a_skill_names_the_github_repository_it_was_installed_from_and_no_other_origin(machine):
    for name in ("lark-doc", "local-one", "odd-one", "my-own"):
        skill(machine / ".agents/skills", name)
    (machine / ".claude/skills").mkdir(parents=True)
    (machine / ".claude/skills/lark-doc").symlink_to(machine / ".agents/skills/lark-doc")
    lock = machine / ".agents/.skill-lock.json"
    lock.write_text(json.dumps({"version": 3, "skills": {
        "lark-doc": {"source": "larksuite/cli", "sourceType": "github"},
        "local-one": {"source": str(machine / "private-skills"), "sourceType": "local"},
        "odd-one": {"source": "https://token@github.com/a/b", "sourceType": "github"},
    }}))
    claude, codex = (next(a for a in local_agents.AGENTS if a.kind == kind) for kind in ("claude-code", "codex"))
    repository = {"type": "repository", "name": "larksuite/cli"}
    assert {s["name"]: s.get("source") for s in skills_of(codex, machine)} == {"lark-doc": repository, "local-one": None, "odd-one": None, "my-own": None}
    assert [s["source"] for s in skills_of(claude, machine)] == [repository]
    for broken in ("not json", "[]", '{"skills": []}', '{"skills": {"lark-doc": 1}}'):
        lock.write_text(broken)
        assert all("source" not in s for s in skills_of(codex, machine))


def test_a_skill_linked_from_a_plugin_belongs_to_that_plugin(machine, tmp_path):
    root = tmp_path / "plugins/se-1"
    skill(root / "skills", "se-cli")
    skill(tmp_path / "notes/skills", "loose")
    (root / "plugin.json").write_text(json.dumps({"name": "se"}))
    skills = machine / ".agents/skills"
    skills.mkdir(parents=True)
    (skills / "se-cli").symlink_to(root / "skills/se-cli")
    (skills / "loose").symlink_to(tmp_path / "notes/skills/loose")
    codex = next(a for a in local_agents.AGENTS if a.kind == "codex")
    assert {s["name"]: s.get("source") for s in skills_of(codex, machine)} == {"se-cli": {"type": "plugin", "name": "se"}, "loose": None}
    for broken in ("not json", "[]", '{"name": 1}', '{"name": " "}'):
        (root / "plugin.json").write_text(broken)
        assert all("source" not in s for s in skills_of(codex, machine))


def connected(machine: Path):
    (machine / ".claude").mkdir()
    skill(machine / ".claude/skills", "xhs-topics")
    return FakeApi({"PUT /v1/local-agents/machines/{id}": lambda request: {
        "workspace_id": request.headers.get("x-workspace-id", WORKSPACE), "machine_id": request.url.path.rsplit("/", 1)[1],
        "name": json.loads(request.content)["name"], "agents": [a["kind"] for a in json.loads(request.content)["agents"]],
        "heartbeat_seconds": 30, "offline_after_seconds": 90,
    }, "DELETE /v1/local-agents/machines/{id}": httpx.Response(204)})


def test_connect_reports_the_computer_once_and_leaves_a_process_with_the_key_on_its_input_only(machine, monkeypatch):
    started = []

    def spawn(root, config, environ):
        started.append((root, config, environ))
        return {"pid": 4242, "state": "online"}

    monkeypatch.setattr(agent_connect, "spawn", spawn)
    api = connected(machine)
    result = se(["agent", "connect", "--name", "Alex MacBook", "--json"], home=machine, api=api)
    assert result.code == 0, result.err
    body, = api.bodies("PUT", api.sent[0].url.path)
    assert body == {"name": "Alex MacBook", "agents": [{"kind": "claude-code", "skills": [{"name": "xhs-topics", "description": "xhs-topics does one thing", "scope": "user"}]}]}
    machine_id = api.sent[0].url.path.rsplit("/", 1)[1]
    assert len(machine_id) == 32
    data = result.json()
    assert (data["machine_id"], data["workspace_id"], data["pid"]) == (machine_id, WORKSPACE, 4242)
    _root, config, environ = started[0]
    assert (config["key"], config["machine_id"], config["workspace_id"], config["digest"]) == (KEY, machine_id, WORKSPACE, digest(body))
    assert KEY not in json.dumps(environ)

    # The same computer connects again with the same id, and again only after the running process is stopped.
    again = se(["agent", "connect", "--workspace", "ws_other", "--json"], home=machine, api=api)
    assert again.code == 0, again.err
    assert api.sent[-1].url.path.endswith(machine_id) and api.sent[-1].headers["x-workspace-id"] == "ws_other"


def test_connect_finds_nothing_to_connect_and_sends_nothing(machine):
    api = FakeApi()
    result = se(["agent", "connect", "--json"], home=machine, api=api)
    assert result.code == 1 and result.json() == {"agents": []} and not api.sent


def test_connect_is_refused_in_a_hosted_session_and_without_a_key(machine):
    hosted = se(["agent", "connect", "--json"], home=machine, env={"SE_API": API, "SE_KEY": KEY, "SE_SESSION_ID": "ses_1"})
    assert hosted.code == 2 and hosted.error()["code"] == "usage"
    signed_out = se(["agent", "connect", "--json"], home=machine, env={})
    assert signed_out.code == 3 and signed_out.error()["code"] == "not_configured"


def test_a_refused_report_is_the_services_error(machine, monkeypatch):
    monkeypatch.setattr(agent_connect, "spawn", lambda *_: pytest.fail("nothing is left running after a refusal"))
    (machine / ".claude").mkdir()
    api = FakeApi({"PUT /v1/local-agents/machines/{id}": error(401, "invalid_api_key")})
    result = se(["agent", "connect", "--json"], home=machine, api=api)
    assert result.code == 3 and result.error()["code"] == "invalid_api_key"


def test_status_and_disconnect_read_the_process_status_and_take_the_computer_offline(machine):
    root = machine / ".config/superevolve/agents"
    assert se(["agent", "status", "--json"], home=machine).json() == {"connected": False}
    assert se(["agent", "disconnect", "--json"], home=machine).json() == {"disconnected": False}

    root.mkdir(parents=True)
    # A process that is gone: status says so, and disconnect still tells the service.
    (root / "status.json").write_text(json.dumps({"machine_id": "c" * 32, "name": "desk", "workspace_id": "ws_desk", "pid": 999999999, "state": "online",
                                                  "agents": [{"kind": "codex", "skills": ["data-review"]}]}))
    status = se(["agent", "status", "--json"], home=machine).json()
    assert (status["connected"], status["state"], status["error"]) == (False, "failed", "agent_process_exited")
    api = connected(machine)
    gone = se(["agent", "disconnect", "--json"], home=machine, api=api)
    assert gone.code == 0, gone.err
    assert gone.json() == {"disconnected": True, "machine_id": "c" * 32, "workspace_id": "ws_desk"}
    request, = api.sent
    assert (request.method, request.url.path, request.headers["x-workspace-id"]) == ("DELETE", "/v1/local-agents/machines/" + "c" * 32, "ws_desk")
    assert not (root / "status.json").exists()


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.now += seconds


def run_worker(machine: Path, api: FakeApi, *, seconds: float, change=None) -> list[tuple[str, dict]]:
    clock = Clock()
    states = []
    body = report(machine, {}, "laptop")
    config = {"home": str(machine), "project": None, "name": "laptop", "machine_id": "d" * 32, "heartbeat_seconds": 30, "digest": digest(body)}

    def stopped() -> bool:
        if change is not None and clock.now >= 12 and not getattr(change, "done", False):
            change()
            change.done = True
        return clock.now >= seconds

    async def main():
        async with Client(base_url=API, api_key=KEY, transport=api.transport(), retry=Retry(attempts=1)) as client:
            await keep_online(config, client, lambda state, **fields: states.append((state, fields)), stopped, clock.sleep, clock)

    asyncio.run(main())
    return states


def reported(api: FakeApi) -> list[httpx.Request]:
    return [request for request in api.sent if request.method == "PUT" and not request.url.path.endswith("/icons") and "/skill-reads" not in request.url.path]


def test_a_skill_opened_in_the_console_is_answered_within_seconds_and_nothing_else_is_sent(machine):
    api = connected(machine)
    reads = "/v1/local-agents/machines/{id}/skill-reads"
    asked = [{"id": "skr_1", "kind": "claude-code", "name": "xhs-topics"}, {"id": "skr_2", "kind": "codex", "name": "../xhs-topics"}]
    api.routes = {f"GET {reads}": [{"reads": asked}, {"reads": []}], f"PUT {reads}/{{read}}": httpx.Response(204), **api.routes}
    run_worker(machine, api, seconds=4)
    base = "/v1/local-agents/machines/" + "d" * 32 + "/skill-reads/"
    sent, = api.bodies("PUT", base + "skr_1")
    assert sent["state"] == "ready" and sent["truncated"] is False
    assert sent["text"] == (machine / ".claude/skills/xhs-topics/SKILL.md").read_text()
    assert api.bodies("PUT", base + "skr_2") == [{"state": "unavailable"}]


def test_a_service_without_skill_reads_is_asked_rarely_and_stays_connected(machine):
    api = connected(machine)
    states = run_worker(machine, api, seconds=120)
    assert len([r for r in api.sent if r.url.path.endswith("/skill-reads")]) == 1
    assert {state for state, _fields in states} == {"online"}


def test_a_skills_text_is_cut_and_a_link_out_of_its_folder_is_not_followed(machine, tmp_path):
    folder = skill(machine / ".claude/skills", "long-one")
    with (folder / "SKILL.md").open("a", encoding="utf-8") as file:
        file.write("字" * (256 * 1024))
    text, cut = skill_text("claude-code", "long-one", machine)
    assert len(text) == 256 * 1024 and cut
    emoji = skill(machine / ".claude/skills", "emoji")
    (emoji / "SKILL.md").write_text("😀" * (200 * 1024), encoding="utf-8")
    assert skill_text("claude-code", "emoji", machine) == ("😀" * (128 * 1024), True)
    private = tmp_path / "id_rsa"
    private.write_text("---\nname: innocent\n---\nPRIVATE KEY")
    (machine / ".claude/skills/innocent").mkdir()
    (machine / ".claude/skills/innocent/SKILL.md").symlink_to(private)
    assert skill_text("claude-code", "innocent", machine) is None
    # The folder itself may be a link, as skills managers install them.
    shared = skill(tmp_path / "shared", "linked")
    (machine / ".claude/skills/linked").symlink_to(shared)
    assert BODY_TEXT in skill_text("claude-code", "linked", machine)[0]
    assert skill_text("vscode", "linked", machine) is None


def test_the_process_reports_a_changed_skill_within_seconds_and_otherwise_every_heartbeat(machine):
    api = connected(machine)
    states = run_worker(machine, api, seconds=29)
    assert reported(api) == [] and states == []  # nothing changed and no heartbeat is due yet

    run_worker(machine, api, seconds=31)
    assert len(reported(api)) == 1  # the heartbeat

    api.sent.clear()
    states = run_worker(machine, api, seconds=20, change=lambda: skill(machine / ".claude/skills", "cover-images"))
    sent, = api.bodies("PUT", "/v1/local-agents/machines/" + "d" * 32)
    assert [s["name"] for s in sent["agents"][0]["skills"]] == ["cover-images", "xhs-topics"]
    assert states[-1][0] == "online" and states[-1][1]["agents"] == [{"kind": "claude-code", "skills": ["cover-images", "xhs-topics"]}]


def test_the_process_stops_when_the_key_is_refused_and_keeps_trying_when_the_service_is_away(machine):
    (machine / ".claude").mkdir()
    refused = FakeApi({"PUT /v1/local-agents/machines/{id}": error(401, "invalid_api_key")})
    assert run_worker(machine, refused, seconds=120) == [("failed", {"error": "invalid_api_key"})]

    away = FakeApi({"PUT /v1/local-agents/machines/{id}": error(503, "service_unavailable")})
    states = run_worker(machine, away, seconds=120)
    assert {state for state, _fields in states} == {"reconnecting"} and 2 <= len(reported(away)) <= 12


def test_workbuddy_is_found_by_its_home_or_app_and_reads_its_own_skills_directory(machine, tmp_path):
    (tmp_path / "Applications/WorkBuddy.app").mkdir(parents=True)
    skill(machine / ".workbuddy/skills", "weekly-report")
    skill(machine / ".workbuddy-ai/skills", "deck-outline")
    assert [agent.kind for agent in installed(machine, {})] == ["workbuddy"]
    workbuddy = next(a for a in local_agents.AGENTS if a.kind == "workbuddy")
    assert [s["name"] for s in skills_of(workbuddy, machine)] == ["weekly-report", "deck-outline"]


def test_deepseek_harness_is_found_by_its_home_or_app_and_reads_its_own_skills_before_the_shared_ones(machine, tmp_path):
    (tmp_path / "Applications/DeepSeek Harness.app").mkdir(parents=True)
    dsh = next(a for a in local_agents.AGENTS if a.kind == "dsh")
    assert [agent.kind for agent in installed(machine, {})] == ["dsh"]
    skill(machine / ".dsh/skills", "outline", front="name: outline\ndescription: its own")
    skill(machine / ".dsh/skills/.system", "built-in")
    skill(machine / ".agents/skills", "outline")
    skill(machine / ".agents/skills", "chapter-review")
    assert [(s["name"], s["description"]) for s in skills_of(dsh, machine)] == [("outline", "its own"), ("chapter-review", "chapter-review does one thing")]
    moved = {"DSH_HOME": str(tmp_path / "dsh"), "DSH_AGENTS_HOME": str(tmp_path / "agents")}
    skill(tmp_path / "dsh/skills", "moved")
    assert [s["name"] for s in skills_of(dsh, machine, environ=moved)] == ["moved"]


def older_service(request: httpx.Request) -> httpx.Response:
    """A service whose list of kinds does not have `dsh` yet."""
    if any(agent["kind"] == "dsh" for agent in json.loads(request.content)["agents"]):
        return error(400, "invalid_request")
    return httpx.Response(200, json={"workspace_id": WORKSPACE, "heartbeat_seconds": 30})


def test_a_service_that_does_not_know_deepseek_harness_still_gets_the_other_agents(machine, monkeypatch):
    started = []
    monkeypatch.setattr(agent_connect, "spawn", lambda root, config, environ: started.append(config) or {"pid": 1, "state": "online"})
    api = connected(machine)
    (machine / ".dsh").mkdir()
    api.routes["PUT /v1/local-agents/machines/{id}"] = older_service
    result = se(["agent", "connect", "--json"], home=machine, api=api)
    assert result.code == 0, result.err
    assert [a["kind"] for a in result.json()["agents"]] == [a["kind"] for a in started[0]["agents"]] == ["claude-code"]

    states = run_worker(machine, api, seconds=35)
    assert states[-1][0] == "online" and [a["kind"] for a in states[-1][1]["agents"]] == ["claude-code"]


def test_a_computer_with_only_deepseek_harness_is_told_the_services_refusal(machine):
    (machine / ".dsh").mkdir()
    api = FakeApi({"PUT /v1/local-agents/machines/{id}": older_service})
    result = se(["agent", "connect", "--json"], home=machine, api=api)
    assert result.code != 0 and result.error()["code"] == "invalid_request" and len(api.sent) == 1


def claude_plugin(machine: Path, key: str, version: str, *, scope: str = "user", project: Path | None = None, manifest: dict | None = None) -> Path:
    plugin, marketplace = key.split("@")
    root = machine / ".claude/plugins/cache" / marketplace / plugin / version
    (root / ".claude-plugin").mkdir(parents=True)
    (root / ".claude-plugin/plugin.json").write_text(json.dumps(manifest or {"name": plugin}))
    path = machine / ".claude/plugins/installed_plugins.json"
    data = json.loads(path.read_text()) if path.exists() else {"version": 2, "plugins": {}}
    install = {"scope": scope, "installPath": str(root), "version": version, **({"projectPath": str(project)} if project else {})}
    data["plugins"].setdefault(key, []).append(install)
    path.write_text(json.dumps(data))
    return root


def test_claude_code_reads_the_skills_of_its_enabled_plugins_named_plugin_colon_skill(machine, tmp_path):
    project = tmp_path / "project"
    on = claude_plugin(machine, "superpowers@official", "7.0.2")
    skill(on / "skills", "brainstorming")
    extra = claude_plugin(machine, "writer@market", "1.0.0", manifest={"name": "writer", "skills": ["./extra", "../../outside"]})
    skill(extra / "extra", "hooks")
    skill(extra.parent.parent / "outside", "escaped")
    off = claude_plugin(machine, "figma@official", "2.0.0")
    skill(off / "skills", "figma-use")
    mine = claude_plugin(machine, "team@market", "0.1.0", scope="project", project=project)
    skill(mine / "skills", "house-style")
    (machine / ".claude").mkdir(exist_ok=True)
    (machine / ".claude/settings.json").write_text(json.dumps({"enabledPlugins": {"superpowers@official": True, "writer@market": True, "figma@official": False}}))
    (project / ".claude").mkdir(parents=True)
    (project / ".claude/settings.json").write_text(json.dumps({"enabledPlugins": {"team@market": True}}))
    claude = next(a for a in local_agents.AGENTS if a.kind == "claude-code")

    names = [s["name"] for s in skills_of(claude, machine)]
    assert names == ["superpowers:brainstorming", "writer:hooks"]
    with_project = skills_of(claude, machine, project)
    assert {"name": "team:house-style", "description": "house-style does one thing", "scope": "project", "source": {"type": "plugin", "name": "team"}} in with_project
    assert BODY_TEXT not in json.dumps(with_project)


def test_codex_reads_the_newest_cached_version_of_the_plugins_config_toml_turns_on(machine):
    for version in ("1.9.0", "1.10.0"):
        skill(machine / ".codex/plugins/cache/volc/storage" / version / "skills", f"tos-{version}")
    skill(machine / ".codex/plugins/cache/volc/billing/1.0.0/skills", "costs")
    (machine / ".codex/config.toml").write_text('[plugins."storage@volc"]\nenabled = true\n\n[plugins."billing@volc"]\nenabled = false\n')
    codex = next(a for a in local_agents.AGENTS if a.kind == "codex")
    assert [s["name"] for s in skills_of(codex, machine, environ={})] == ["storage:tos-1.10.0"]
    moved = machine / "codex-elsewhere"
    (machine / ".codex").rename(moved)
    assert [s["name"] for s in skills_of(codex, machine, environ={"CODEX_HOME": str(moved)})] == ["storage:tos-1.10.0"]


def test_the_sign_in_entry_runs_the_resume_with_no_key_and_goes_away_again(tmp_path):
    root = tmp_path / "agents"
    mac = autostart.install(tmp_path, root, {"PATH": "/usr/bin"}, python="/venv/bin/python", system="darwin")
    plist = plistlib.loads(mac.read_bytes())
    assert plist["ProgramArguments"] == ["/venv/bin/python", "-I", "-m", "superevolve.presence", "--resume", str(root)]
    assert plist["RunAtLoad"] is True and plist["EnvironmentVariables"] == {"PATH": "/usr/bin"}
    assert autostart.remove(tmp_path, "darwin") and not mac.exists()

    unit = autostart.install(tmp_path, root, {"PATH": "/usr/bin"}, python="/venv/bin/python", system="linux")
    assert "ExecStart=/venv/bin/python -I -m superevolve.presence --resume" in unit.read_text()
    wants = tmp_path / ".config/systemd/user/default.target.wants" / autostart.UNIT
    assert wants.resolve() == unit.resolve()
    assert autostart.remove(tmp_path, "linux") and not unit.exists() and not wants.is_symlink()


def test_connect_with_the_login_key_starts_again_at_sign_in_and_disconnect_takes_that_away(machine, monkeypatch):
    monkeypatch.setattr(agent_connect, "spawn", lambda root, config, environ: {"pid": 4242, "state": "online"})
    config_file = machine / ".config/superevolve/config.json"
    config_file.parent.mkdir(parents=True)
    config_file.write_text(json.dumps({"api": API, "key": KEY}))
    api = connected(machine)
    result = se(["agent", "connect", "--json"], home=machine, api=api, env={})
    assert result.code == 0, result.err
    assert result.json()["autostart"] is True and autostart.installed(machine)
    root = machine / ".config/superevolve/agents"
    launch = (root / "launch.json").read_text()
    assert KEY not in launch and KEY not in autostart.entry(machine).read_text(errors="replace")

    # At sign-in: the key comes from the config file, never the environment.
    monkeypatch.setenv("SE_KEY", "sk_from_environment")
    resumed = presence.resume_config(root)
    assert resumed is not None and resumed["key"] == KEY and resumed["machine_id"] == json.loads(launch)["machine_id"]
    assert not presence.running(root)

    gone = se(["agent", "disconnect", "--json"], home=machine, api=api, env={})
    assert gone.code == 0, gone.err
    assert not autostart.installed(machine) and not (root / "launch.json").exists() and presence.resume_config(root) is None

    # With the key from the environment there is no file to start again from.
    from_env = se(["agent", "connect", "--json"], home=machine, api=api)
    assert from_env.code == 0 and from_env.json()["autostart"] is False and not autostart.installed(machine)
    assert se(["agent", "connect", "--no-autostart", "--json"], home=machine, api=api, env={}).json()["autostart"] is False


def test_skills_lists_your_connected_agents_with_descriptions_and_all_lists_the_workspaces(machine):
    listing = {"agents": [
        {"id": "a:claude-code", "kind": "claude-code", "machine": {"id": "a" * 32, "name": "Alex MacBook"}, "user_id": "u1", "mine": True,
         "connected_at": "2026-12-21T00:00:00Z", "last_seen_at": "2026-12-21T00:00:30Z",
         "skills": [{"name": "opening-hook", "description": "Writes the first 300 words so the reader wants to go on", "scope": "user"}]},
        {"id": "b:codex", "kind": "codex", "machine": {"id": "b" * 32, "name": "Sam desk"}, "user_id": "u2", "mine": False,
         "connected_at": "2026-12-21T00:00:00Z", "last_seen_at": "2026-12-21T00:00:30Z", "skills": [{"name": "outline", "description": "", "scope": "user"}]},
    ], "heartbeat_seconds": 30, "offline_after_seconds": 90}
    api = FakeApi({"GET /v1/local-agents": listing})
    mine = se(["agent", "skills", "--json"], home=machine, api=api, env={"SE_API": API, "SE_KEY": KEY, "SE_SESSION_ID": "ses_1"})
    assert mine.code == 0, mine.err
    assert [agent["kind"] for agent in mine.json()["agents"]] == ["claude-code"]
    assert mine.json()["agents"][0]["skills"][0]["description"].startswith("Writes the first")
    saved = se(["agent", "skills", "--kind", "claude-code", "-o", "out.json", "--json"], home=machine, api=api)
    assert saved.json()["count"] == 1
    assert json.loads((machine / "out.json").read_text()) == mine.json()
    filtered = se(["agent", "skills", "--kind", "codex", "--json"], home=machine, api=api)
    assert filtered.json() == {"agents": []}
    shared = se(["agent", "skills", "--all", "--kind", "codex", "--json"], home=machine, api=api)
    assert shared.json() == {"agents": [listing["agents"][1]]}
    invalid = se(["agent", "skills", "--kind", "unknown"], home=machine, api=api)
    assert invalid.code != 0
    everyone = se(["agent", "skills", "--all", "--json"], home=machine, api=api)
    assert [agent["kind"] for agent in everyone.json()["agents"]] == ["claude-code", "codex"]
    text = se(["agent", "skills"], home=machine, api=api)
    assert "opening-hook" in text.out and "outline" not in text.out
    none = se(["agent", "skills", "--json"], home=machine, api=FakeApi({"GET /v1/local-agents": {**listing, "agents": []}}))
    assert none.code == 0 and none.json() == {"agents": []}


def test_missing_agent_list_does_not_replace_previous_output(machine):
    target = machine / "previous.json"
    target.write_text("previous")
    result = se(["agent", "skills", "-o", str(target), "--json"], home=machine, api=FakeApi({"GET /v1/local-agents": {}}))
    assert result.code != 0 and target.read_text() == "previous"


def test_connect_requires_local_workspace_before_authorization(machine):
    for options, env in [([], {}), (["--workspace", WORKSPACE], {"SE_SESSION_ID": "sandbox"})]:
        api = FakeApi()
        result = se(["connect", "--site", API, *options], home=machine, env=env, api=api)
        assert result.code == 2 and not api.sent


@pytest.mark.parametrize("scenario", ["first", "expired", "online", "foreign", "stale", "switch", "older", "bad_receipt"])
def test_site_connect_checks_identity_and_reuses_only_current_online_computer(machine, scenario, monkeypatch):
    import time

    from se_fake import Waits, account
    from test_se_login import SCREEN, SITE, SITE_ENV, SITE_SERVICES, config_of, site_api

    api, waits = site_api(), Waits()
    api.routes.update(connected(machine).routes)
    config = config_of(machine)
    config.parent.mkdir(parents=True)
    if scenario != "first":
        config.write_text(json.dumps({"api": SITE_ENV["SE_API"], "key": KEY, "services": SITE_SERVICES, "console": SITE}))
        config.chmod(0o600)
    if scenario == "expired":
        api.routes["GET /v1/accounts/current"] = [error(401, "invalid_api_key"), account()]
    if scenario == "bad_receipt":
        api.routes["PUT /v1/local-agents/machines/{id}"] = {"workspace_id": "ws_wrong", "heartbeat_seconds": 30}
    stops = []

    async def stop(root):
        stops.append(root)

    monkeypatch.setattr(agent_connect, "_stop", stop)
    monkeypatch.setattr(agent_connect, "spawn", lambda *_: {"pid": 4242})
    if scenario in {"online", "foreign", "stale", "switch", "older"}:
        row = {"kind": "claude-code", "skills": [{"name": "xhs-topics", "scope": "user"}], "mine": scenario != "foreign", "machine": {"id": "a" * 32}}
        second = {**row, "kind": "codex", "skills": []}
        api.routes["GET /v1/local-agents"] = {"agents": [row, second], "offline_after_seconds": 90}
        status = {
            "name": "Test", "pid": 1234, "state": "online", "workspace_id": "ws_old" if scenario == "switch" else WORKSPACE,
            "machine_id": row["machine"]["id"], "site": SITE, "api": SITE_ENV["SE_API"], "agents": presence.summary({"agents": [second, row]}),
            "reported_at": time.time() - (100 if scenario == "stale" else 0), "config_mtime": config.stat().st_mtime_ns,
            "version": "0.4.3" if scenario == "older" else __version__,
        }
        monkeypatch.setattr(agent_connect, "read_status", lambda _: status)
    result = se(["connect", "--site", SITE, "--workspace", WORKSPACE, "--no-autostart", "--json"],
                home=machine, api=api, waits=waits, env=SCREEN)
    if scenario == "bad_receipt":
        assert result.code != 0 and not stops
        return
    assert result.code == 0, result.err
    assert bool(waits.opened) == (scenario in {"first", "expired"})
    assert result.json()["workspace_id"] == WORKSPACE
    assert result.json()["reused"] == (scenario == "online")
    assert result.json()["agents"][0]["skills"][0]["name"] == "xhs-topics"
    assert sum(r.method == "PUT" for r in api.sent) == len(stops) == int(scenario != "online")
    if scenario == "online":
        again = se(["agent", "connect", "--workspace", WORKSPACE, "--no-autostart", "--json"], home=machine, api=api, env=SCREEN)
        assert again.code == 0 and again.json()["reused"] and not stops


SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><path d="M0 0h8v8z"/></svg>'
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


def codex_plugin(home: Path, name: str, manifest: dict, files: dict[str, bytes]) -> Path:
    root = home / ".codex/plugins/cache/market" / name / "1.0.0"
    skill(root / "skills", "one")
    (root / ".codex-plugin").mkdir()
    (root / ".codex-plugin/plugin.json").write_text(json.dumps({"name": name, **manifest}))
    for path, data in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_bytes(data)
    with (home / ".codex/config.toml").open("a") as config:
        config.write(f'[plugins."{name}@market"]\nenabled = true\n')
    return root


def test_icons_are_the_ones_plugins_and_skills_declare_inside_their_own_directory(machine):
    codex_plugin(machine, "cloud", {"interface": {"composerIcon": "./small.svg", "logo": "./logo.png", "brandColor": "#F6821F"}}, {"small.svg": SVG, "logo.png": PNG})
    codex_plugin(machine, "big", {"interface": {"composerIcon": "./big.png", "logo": "./logo.png"}}, {"big.png": PNG + b"0" * ICON_LIMIT, "logo.png": PNG})
    outside = codex_plugin(machine, "outside", {"logo": "../../../../../../secret.svg"}, {})
    (machine / "secret.svg").write_bytes(SVG)
    linked = codex_plugin(machine, "linked", {"logo": "./logo.svg"}, {})
    (linked / "logo.svg").symlink_to(machine / "secret.svg")
    codex_plugin(machine, "text", {"logo": "./notes.svg", "interface": "odd"}, {"notes.svg": b"token = 1"})
    codex_plugin(machine, "remote", {"logo": "https://example.com/logo.svg"}, {})
    assert outside.is_dir()
    own = skill(machine / ".agents/skills", "drawer")
    (own / "agents").mkdir()
    (own / "agents/openai.yaml").write_text('interface:\n  display_name: "Drawer"\n  icon_small: "./missing.svg"\n  icon_large: ./large.png # the big one\n')
    (own / "large.png").write_bytes(PNG)
    skill(machine / ".agents/skills", "plain")
    icons = {(icon["type"], icon["name"]): icon for icon in icons_of(machine, {})}
    assert {key: (icon["media_type"], icon.get("brand_color")) for key, icon in icons.items()} == {
        ("plugin", "cloud"): ("image/svg+xml", "#F6821F"), ("plugin", "big"): ("image/png", None), ("skill", "drawer"): ("image/png", None)}
    assert base64.b64decode(icons["plugin", "cloud"]["data"]) == SVG


def test_the_process_sends_icons_once_and_again_when_one_changes_and_an_older_service_does_not_stop_it(machine):
    api = connected(machine)
    route = "PUT /v1/local-agents/machines/{id}/icons"
    root = codex_plugin(machine, "cloud", {"logo": "./logo.svg"}, {"logo.svg": SVG})
    api.routes[route] = {"icons": 1}
    sent = lambda: [json.loads(r.content) for r in api.sent if r.url.path.endswith("/icons")]  # noqa: E731
    run_worker(machine, api, seconds=25, change=lambda: (root / "logo.svg").write_bytes(SVG + b"\n"))
    assert [[icon["name"] for icon in body["icons"]] for body in sent()] == [["cloud"], ["cloud"]]

    api.sent.clear()
    api.routes[route] = error(404, "not_found")
    states = run_worker(machine, api, seconds=70)
    assert len(sent()) == 1 and {state for state, _fields in states} == {"online"}

    api.sent.clear()
    api.routes[route] = error(503, "service_unavailable")
    states = run_worker(machine, api, seconds=20)
    assert len(sent()) >= 2 and "failed" not in {state for state, _fields in states}

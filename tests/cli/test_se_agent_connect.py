"""se agent connect|status|disconnect: which agents a computer has and the skills each reads, only
their names and descriptions sent, kept online in the background, taken offline on disconnect."""

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from se_fake import API, KEY, FakeApi, error, se

from superevolve import local_agents
from superevolve.commands import agent_connect
from superevolve.local_agents import (
    frontmatter,
    installed,
    read_skill,
    report,
    skills_of,
)
from superevolve.presence import digest, keep_online
from superevolve_sdk import Client, Retry

WORKSPACE = "ws_test"
BODY_TEXT = "SECRET-INSTRUCTIONS: never leave this computer"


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


def test_each_agent_reads_its_own_directories_project_first_and_superevolves_skills_are_left_out(machine, tmp_path):
    project = tmp_path / "project"
    skill(machine / ".claude/skills", "xhs-topics")
    skill(machine / ".claude/skills/synced", "viral-titles")  # a claude.ai account's skills, one level further
    skill(machine / ".claude/skills", "superevolve-eval")
    (machine / ".claude/skills/.superevolve-skills.json").write_text(json.dumps({"channel": "prod", "skills": ["superevolve-eval"]}))
    skill(machine / ".agents/skills", "data-review")
    skill(project / ".claude/skills", "xhs-topics", front="name: xhs-topics\ndescription: the project's own")
    claude, codex = (next(a for a in local_agents.AGENTS if a.kind == kind) for kind in ("claude-code", "codex"))

    assert [s["name"] for s in skills_of(claude, machine)] == ["viral-titles", "xhs-topics"]
    with_project = skills_of(claude, machine, project)
    assert with_project[0] == {"name": "xhs-topics", "description": "the project's own", "scope": "project"}
    assert [s["name"] for s in skills_of(codex, machine)] == ["data-review"]

    (machine / ".claude").mkdir(exist_ok=True)
    (machine / ".codex").mkdir()
    sent = report(machine, {}, "laptop")
    assert sent["name"] == "laptop"
    assert [(a["kind"], [s["name"] for s in a["skills"]]) for a in sent["agents"]] == [("claude-code", ["viral-titles", "xhs-topics"]), ("codex", ["data-review"])]
    assert BODY_TEXT not in json.dumps(sent) and "private" not in json.dumps(sent)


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


def test_the_process_reports_a_changed_skill_within_seconds_and_otherwise_every_heartbeat(machine):
    api = connected(machine)
    states = run_worker(machine, api, seconds=29)
    assert api.sent == [] and states == []  # nothing changed and no heartbeat is due yet

    run_worker(machine, api, seconds=31)
    assert len(api.sent) == 1  # the heartbeat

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
    assert {state for state, _fields in states} == {"reconnecting"} and 2 <= len(away.sent) <= 12

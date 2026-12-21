"""se evolve accept install: an approved version put where Claude Code, Codex or OpenCode reads it."""

import hashlib
import io
import json
import tarfile

import httpx

from se_fake import FakeApi, error, se


def bundle(files: dict[str, str]) -> tuple[bytes, str]:
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w:gz") as archive:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    body = raw.getvalue()
    return body, hashlib.sha256(body).hexdigest()


def served(*versions: tuple[str, dict[str, str]]) -> FakeApi:
    routes = {}
    for acceptance_id, files in versions:
        body, digest = bundle(files)
        routes[f"GET /molt/v1/acceptances/{acceptance_id}/bundle"] = httpx.Response(200, content=body, headers={"x-bundle-sha256": digest})
    return FakeApi(routes)


V1 = {"CLAUDE.md": "# v1", "skills/novel/SKILL.md": "novel", "skills/outline/SKILL.md": "outline", "commands/plan.md": "plan",
      "settings.json": json.dumps({"permissions": {"allow": ["Bash"]}, "env": {"ANTHROPIC_API_KEY": "leak"}}), "notes.txt": "kept aside"}
V2 = {"CLAUDE.md": "# v2", "skills/novel/SKILL.md": "novel 2"}


def test_claude_user_install_then_nothing_then_the_next_version_replaces_it(tmp_path):
    home = tmp_path / "home"
    config = home / ".claude"
    config.mkdir(parents=True)
    (config / "settings.json").write_text(json.dumps({"cleanupPeriodDays": 36500}))
    api = served(("acc_1", V1), ("acc_2", V2))
    env = {"SE_API": "https://api.test", "SE_KEY": "sk-live-0123456789abcdef", "HOME": str(home)}
    ran = se(["evolve", "accept", "install", "acc_1", "--target", "claude", "--json"], home=home, api=api, env=env)
    assert ran.code == 0, ran.err
    assert (config / "CLAUDE.md").read_text() == "# v1" and (config / "skills/outline/SKILL.md").exists() and (config / "commands/plan.md").exists()
    settings = json.loads((config / "settings.json").read_text())
    assert settings == {"cleanupPeriodDays": 36500, "permissions": {"allow": ["Bash"]}}, "only the behavioural keys come over, beside what was there"
    assert ran.json()["left_out"] == ["notes.txt"]
    # As the session service does before every turn: the driver's own settings.json, written whole.
    (config / "settings.json").write_text(json.dumps({"cleanupPeriodDays": 36500}))
    again = se(["evolve", "accept", "install", "acc_1", "--target", "claude", "--json"], home=home, api=api, env=env)
    assert (again.code, again.json()["installed"]) == (0, False)
    assert json.loads((config / "settings.json").read_text()) == {"cleanupPeriodDays": 36500, "permissions": {"allow": ["Bash"]}}
    assert len([r for r in api.sent if r.url.path.endswith("/acc_1/bundle")]) == 1, "an installed version is not fetched again"
    ran = se(["evolve", "accept", "install", "acc_2", "--target", "claude", "--json"], home=home, api=api, env=env)
    assert ran.code == 0, ran.err
    assert (config / "CLAUDE.md").read_text() == "# v2" and not (config / "skills/outline/SKILL.md").exists()
    assert not (config / "commands/plan.md").exists()
    assert json.loads((config / "settings.json").read_text()) == {"cleanupPeriodDays": 36500}, "a setting the old version brought goes with it"


def test_codex_follows_codex_home_and_a_project_install_does_not_touch_the_user(tmp_path):
    home = tmp_path / "home"
    api = served(("acc_1", {"AGENTS.md": "# codex", "skills/a/SKILL.md": "a", "CLAUDE.md": "# not codex"}))
    env = {"SE_API": "https://api.test", "SE_KEY": "sk-live-0123456789abcdef", "HOME": str(home), "CODEX_HOME": str(tmp_path / "state/codex")}
    ran = se(["evolve", "accept", "install", "acc_1", "--target", "codex", "--json"], home=home, api=api, env=env)
    assert ran.code == 0, ran.err
    assert (tmp_path / "state/codex/AGENTS.md").read_text() == "# codex" and (home / ".agents/skills/a/SKILL.md").exists()
    assert ran.json()["left_out"] == ["CLAUDE.md"]
    project = tmp_path / "shop"
    project.mkdir()
    ran = se(["evolve", "accept", "install", "acc_1", "--target", "codex", "--project", str(project), "--json"], home=home, api=api, env=env)
    assert ran.code == 0 and (project / "AGENTS.md").exists() and (project / ".agents/skills/a/SKILL.md").exists()


def test_files_and_settings_se_did_not_put_there_are_not_overwritten(tmp_path):
    project = tmp_path / "shop"
    (project / ".claude").mkdir(parents=True)
    (project / "CLAUDE.md").write_text("# mine")
    api = served(("acc_1", V1))
    ran = se(["evolve", "accept", "install", "acc_1", "--target", "claude", "--project", str(project), "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.error()["code"]) == (4, "version_conflict")
    assert (project / "CLAUDE.md").read_text() == "# mine" and not (project / ".claude/skills").exists()
    (project / "CLAUDE.md").unlink()
    (project / ".claude/settings.json").write_text(json.dumps({"permissions": {"deny": ["Bash"]}}))
    ran = se(["evolve", "accept", "install", "acc_1", "--target", "claude", "--project", str(project), "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.error()["code"]) == (4, "version_conflict")
    assert json.loads((project / ".claude/settings.json").read_text()) == {"permissions": {"deny": ["Bash"]}}


def test_a_version_not_approved_installs_nothing(tmp_path):
    api = FakeApi({"GET /molt/v1/acceptances/acc_1/bundle": error(409, "acceptance_not_approved")})
    ran = se(["evolve", "accept", "install", "acc_1", "--target", "claude", "--json"], home=tmp_path, api=api,
             env={"SE_API": "https://api.test", "SE_KEY": "sk-live-0123456789abcdef", "HOME": str(tmp_path)})
    assert ran.error()["code"] == "acceptance_not_approved"
    assert not (tmp_path / ".claude").exists()


# A bundle as an OpenCode evaluation read it: instructions, skills in both places it reads them,
# agents and commands under .opencode/, and settings in opencode.jsonc (comments, trailing commas).
OPENCODE = {
    "AGENTS.md": "# rules",
    "skills/novel/SKILL.md": "novel",
    ".opencode/skills/outline/SKILL.md": "outline",
    ".opencode/agents/critic.md": "critic",
    ".opencode/commands/plan.md": "plan",
    ".opencode/package.json": "{}",
    "opencode.jsonc": """{
  // what the agents may do
  "permission": {"bash": "ask"},
  "agent": {"critic": {"prompt": "be harsh", "model": "openai/gpt-x", "temperature": 0.2,}},
  "command": {"plan": {"template": "plan it // carefully", "agent": "critic"}},
  "provider": {"openai": {"options": {"apiKey": "leak"}}},
}""",
    "CLAUDE.md": "# not for opencode",
}


def test_opencode_user_install_follows_xdg_and_carries_over_what_the_evaluation_did(tmp_path):
    home = tmp_path / "home"
    config = tmp_path / "xdg" / "opencode"
    config.mkdir(parents=True)
    (config / "opencode.json").write_text(json.dumps({"theme": "dark"}))
    api = served(("acc_1", OPENCODE))
    env = {"SE_API": "https://api.test", "SE_KEY": "sk-live-0123456789abcdef", "HOME": str(home), "XDG_CONFIG_HOME": str(tmp_path / "xdg")}
    ran = se(["evolve", "accept", "install", "acc_1", "--target", "opencode"], home=home, api=api, env=env)
    assert ran.code == 0, ran.err
    assert (config / "AGENTS.md").read_text() == "# rules"
    assert (config / "skills/novel/SKILL.md").read_text() == "novel" and (config / "skills/outline/SKILL.md").read_text() == "outline"
    assert (config / "agents/critic.md").exists() and (config / "commands/plan.md").exists()
    # The model, the command's agent and the provider (with its key) are the member's own, as in the evaluation.
    assert json.loads((config / "opencode.json").read_text()) == {
        "theme": "dark", "permission": {"bash": "ask"},
        "agent": {"critic": {"prompt": "be harsh", "temperature": 0.2}}, "command": {"plan": {"template": "plan it // carefully"}}}
    assert ran.out.splitlines() == [
        f"Installed acc_1 into OpenCode ({config}): instructions, 2 skills, 1 agent, 1 command, 3 settings",
        "Not installed, as OpenCode does not read them: .opencode/package.json, CLAUDE.md"]
    assert not (home / ".config").exists()


def test_opencode_project_install_uses_the_projects_own_places(tmp_path):
    project = tmp_path / "shop"
    project.mkdir()
    api = served(("acc_1", OPENCODE))
    env = {"SE_API": "https://api.test", "SE_KEY": "sk-live-0123456789abcdef", "HOME": str(tmp_path / "home")}
    ran = se(["evolve", "accept", "install", "acc_1", "--target", "opencode", "--project", str(project), "--json"], home=tmp_path / "home", api=api, env=env)
    assert ran.code == 0, ran.err
    assert (project / "AGENTS.md").exists() and (project / ".opencode/agents/critic.md").exists() and (project / ".opencode/skills/novel/SKILL.md").exists()
    assert json.loads((project / "opencode.json").read_text())["permission"] == {"bash": "ask"}
    assert not (tmp_path / "home").exists()


def test_opencode_refuses_a_bundle_whose_two_skill_directories_name_one_skill(tmp_path):
    api = served(("acc_1", {"skills/novel/SKILL.md": "one", ".opencode/skills/novel/SKILL.md": "two"}))
    env = {"SE_API": "https://api.test", "SE_KEY": "sk-live-0123456789abcdef", "HOME": str(tmp_path / "home"), "XDG_CONFIG_HOME": str(tmp_path / "xdg")}
    ran = se(["evolve", "accept", "install", "acc_1", "--target", "opencode", "--json"], home=tmp_path / "home", api=api, env=env)
    assert (ran.code, ran.error()["code"]) == (6, "version_archive_invalid")
    assert "skills/novel/SKILL.md and .opencode/skills/novel/SKILL.md" in ran.error()["message"]
    assert not (tmp_path / "xdg").exists()

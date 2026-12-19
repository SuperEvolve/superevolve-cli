"""Tests for public Agent Plaza CLI (se agents) and GitHub harness import/sync."""

import hashlib
import io
import os
import re
import subprocess
import tarfile
from pathlib import Path

import httpx
from se_fake import API, KEY, FakeApi, se


def _git(cwd: Path, *args: str) -> str:
    res = subprocess.run(["git", *args], cwd=cwd, text=True, capture_output=True, check=True)
    return res.stdout.strip()


def _plaza_agent(name="ppt-mckinsey", *, agent="claude"):
    return {
        "name": name,
        "latest_version": 1,
        "version_tag": "v1.0.0",
        "candidate_id": "a" * 16,
        "sha256": "b" * 64,
        "agent": agent,
        "description": "McKinsey style slide deck builder",
        "source_repo": "SuperEvolve/plaza-agents",
        "source_ref": "v1.0.0",
        "source_commit": "c" * 40,
        "source_subpath": "agents/ppt/mckinsey",
        "display_metadata": {
            "title": "McKinsey Deck",
            "title_zh": "麦肯锡咨询风 PPT",
            "categories": ["演示文稿"],
            "tags": ["ppt"],
        },
        "yanked_at": None,
        "yanked_reason": None,
        "created_at": "2026-12-18T00:00:00Z",
        "updated_at": "2026-12-18T00:00:00Z",
    }


def test_se_agents_list_show_and_clone(tmp_path):
    agent = _plaza_agent()
    other = {**_plaza_agent("support-bot", agent="codex"), "display_metadata": {"title": "Support", "categories": ["客服"]}}
    detail = {
        **agent,
        "mounted_at": "/opt/bundle",
        "files": [{"path": "AGENTS.md", "size": 42, "sha256": "d" * 64}],
        "versions": [{
            "preset_version_id": "pav_1",
            "name": agent["name"],
            "version": 1,
            "version_tag": "v1.0.0",
            "candidate_id": "a" * 16,
            "sha256": "b" * 64,
            "agent": "claude",
            "description": agent["description"],
            "display_metadata": agent["display_metadata"],
            "created_by": "plaza-registry:superevolve",
            "created_at": "2026-12-18T00:00:00Z",
        }],
    }
    cloned_row = {
        "workspace_id": "ws_home",
        "name": "my-ppt",
        "version": 1,
        "candidate_id": "a" * 16,
        "sha256": "b" * 64,
        "agent": "codex",
        "source": "plaza_clone",
        "source_preset_name": "ppt-mckinsey",
        "source_preset_version": "v1.0.0",
        "message": "Cloned from plaza",
        "snapshot_id": None,
        "publication_id": None,
        "created_by": "user:alice",
        "created_at": "2026-12-18T00:00:00Z",
        "created": True,
    }
    api = FakeApi({
        "GET /v1/harnesses/plaza": httpx.Response(200, json={"agents": [agent, other]}),
        "GET /v1/harnesses/plaza/ppt-mckinsey": httpx.Response(200, json=detail),
        "POST /v1/harnesses/plaza/ppt-mckinsey/clone": httpx.Response(201, json=cloned_row),
    })

    def names(*flags):
        listed = se(["agents", "list", *flags, "--json"], home=tmp_path, api=api)
        assert listed.code == 0, listed.err
        return [item["name"] for item in listed.json()["agents"]]

    assert names() == ["ppt-mckinsey", "support-bot"]
    assert names("--category", "演示") == ["ppt-mckinsey"]
    # An agent runs on the driver it was built with: the list claims no other.
    assert names("--driver", "codex") == ["support-bot"]
    assert names("--driver", "claude") == ["ppt-mckinsey"]
    table = se(["agents", "list"], home=tmp_path, api=api).out.splitlines()
    assert table[0].split() == ["Agent", "Version", "Driver", "Title", "Categories"]
    assert re.split(" {2,}", table[1]) == ["ppt-mckinsey", "v1.0.0", "claude", "McKinsey Deck", "演示文稿"]
    zh = se(["agents", "list"], home=tmp_path, api=api, env={"SE_API": API, "SE_KEY": KEY, "LC_ALL": "zh_CN.UTF-8"}).out.splitlines()
    assert zh[0].split() == ["智能体", "版本", "驱动", "标题", "分类"]
    assert re.split(" {2,}", zh[1])[2:4] == ["claude", "麦肯锡咨询风 PPT"]

    shown = se(["agents", "show", "ppt-mckinsey", "--json"], home=tmp_path, api=api)
    assert shown.code == 0, shown.err
    assert shown.json()["name"] == "ppt-mckinsey"
    assert se(["agents", "show", "ppt-mckinsey"], home=tmp_path, api=api).out.splitlines()[2:] == [
        "Source: SuperEvolve/plaza-agents@ccccccc", "  AGENTS.md  42 bytes",
    ]

    cloned = se(["agents", "clone", "ppt-mckinsey", "--as", "my-ppt", "--agent", "codex", "--json"], home=tmp_path, api=api)
    assert cloned.code == 0, cloned.err
    assert cloned.json()["agent"] == "codex"
    assert cloned.json()["source"] == "plaza_clone"
    assert api.bodies("POST", "/v1/harnesses/plaza/ppt-mckinsey/clone")[-1] == {"name": "my-ppt", "agent": "codex"}
    assert se(["agents", "clone", "ppt-mckinsey"], home=tmp_path, api=api).out == f"Cloned my-ppt@v1  driver: codex  {'b' * 64}\n"
    # Another driver than the one it was built with is the member's call, said plainly.
    other_driver = se(["agents", "clone", "ppt-mckinsey", "--agent", "codex"], home=tmp_path, api=api).out.splitlines()
    assert other_driver[1] == "The agent was built with claude; the platform hasn't run it with codex. Evaluate it before you rely on it."
    zh_clone = se(["agents", "clone", "ppt-mckinsey", "--agent", "codex"], home=tmp_path, api=api,
                  env={"SE_API": API, "SE_KEY": KEY, "LC_ALL": "zh_CN.UTF-8"}).out.splitlines()
    assert zh_clone[1] == "这个智能体是用 claude 做的，平台没有用 codex 跑过它。用之前先自己评测。"


def test_se_agents_pull_unpacks_a_plaza_version_into_a_new_directory(tmp_path):
    raw = b"# McKinsey Deck\n"
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tf:
        entry = tarfile.TarInfo("AGENTS.md")
        entry.size = len(raw)
        tf.addfile(entry, io.BytesIO(raw))
    body = buffer.getvalue()
    api = FakeApi({"GET /v1/harnesses/plaza/ppt-mckinsey/versions/v1.0.0/archive": httpx.Response(200, content=body, headers={
        "x-archive-sha256": hashlib.sha256(body).hexdigest(), "x-harness-version": "1",
        "x-harness-sha256": "b" * 64, "x-harness-agent": "claude", "x-workspace-id": "ws_plaza",
    })})

    pulled = se(["agents", "pull", "ppt-mckinsey@v1.0.0"], home=tmp_path, api=api)
    assert pulled.code == 0, pulled.err
    assert pulled.out == f"Pulled ppt-mckinsey@v1 into {tmp_path / 'ppt-mckinsey'}\n"
    assert (tmp_path / "ppt-mckinsey" / "AGENTS.md").read_bytes() == raw
    again = se(["agents", "pull", "ppt-mckinsey@v1.0.0", "--json"], home=tmp_path, api=api)
    assert again.error()["code"] == "directory_not_empty"


def _github(tmp_path: Path, upstream: Path, **more: str) -> dict[str, str]:
    """The environment of se for a test of import or sync: git takes https://github.com/acme/ppt-agents
    from the local `upstream`, and reads no configuration of this computer."""
    config = tmp_path / "gitconfig"
    config.write_text(f'[url "{upstream}"]\n\tinsteadOf = https://github.com/acme/ppt-agents.git\n', encoding="utf-8")
    return {"SE_API": API, "SE_KEY": KEY, "PATH": os.environ["PATH"], "HOME": str(tmp_path),
            "GIT_CONFIG_GLOBAL": str(config), "GIT_CONFIG_NOSYSTEM": "1", **more}


def test_se_harness_import_and_sync_from_git_repo_with_shared_skills(tmp_path):
    upstream = tmp_path / "upstream-repo"
    upstream.mkdir()
    _git(upstream, "init", "-q")
    _git(upstream, "config", "user.email", "dev@superevolve.ai")
    _git(upstream, "config", "user.name", "Dev")

    skill_dir = upstream / "skills" / "pptx-engine"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text("---\nname: pptx-engine\ndescription: Slides\n---\n", encoding="utf-8")

    agent_dir = upstream / "agents" / "ppt-apple"
    agent_dir.mkdir(parents=True)
    (agent_dir / "AGENTS.md").write_text("# Apple Keynote Style\nMinimalist.\n", encoding="utf-8")
    (agent_dir / "CLAUDE.md").symlink_to("AGENTS.md")
    (agent_dir / "agent.toml").write_text('driver = "codex"\nuses_skills = ["pptx-engine"]\n', encoding="utf-8")

    _git(upstream, "add", ".")
    _git(upstream, "commit", "-q", "-m", "v1")
    _git(upstream, "branch", "release/1.0")
    commit1 = _git(upstream, "rev-parse", "HEAD")

    v1_row = {
        "workspace_id": "ws_home", "name": "ppt-apple", "version": 1, "candidate_id": "a" * 16, "sha256": "1" * 64,
        "agent": "codex", "source": "git_import",
        "source_repo": "acme/ppt-agents", "source_ref": "release/1.0", "source_commit": commit1, "source_subpath": "agents/ppt-apple",
        "message": "Imported", "snapshot_id": None, "publication_id": None,
        "created_by": "user:alice", "created_at": "2026-12-18T00:00:00Z", "created": True,
    }
    v2_row = {**v1_row, "version": 2, "sha256": "2" * 64}
    harness_desc = {
        "workspace_id": "ws_home", "name": "ppt-apple", "latest_version": 1, "agent": "codex",
        "latest_sha256": "1" * 64, "source": "git_import",
        "source_repo": "acme/ppt-agents", "source_ref": "HEAD", "source_commit": commit1, "source_subpath": "agents/ppt-apple",
        "created_at": "2026-12-18T00:00:00Z", "updated_at": "2026-12-18T00:00:00Z", "versions": [v1_row],
    }

    api = FakeApi({
        "POST /v1/harnesses/ppt-apple/versions": [
            httpx.Response(201, json=v1_row),
            httpx.Response(201, json=v2_row),
        ],
        "GET /v1/harnesses/ppt-apple": httpx.Response(200, json=harness_desc),
    })
    # A GIT_DIR inherited from a hook does not send git to that repository.
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    _git(elsewhere, "init", "-q")
    env = _github(tmp_path, upstream, GIT_DIR=str(elsewhere / ".git"))

    imp = se(["harness", "import", "acme/ppt-agents.git@release/1.0", "--subpath", "agents/ppt-apple"], home=tmp_path, api=api, env=env)
    assert imp.code == 0, imp.err
    assert imp.out == f"Imported ppt-apple@v1  source: acme/ppt-agents@{commit1[:7]}  driver: codex\n"
    params = dict(api.sent[-1].url.params)
    assert params["source"] == "git_import"
    assert params["source_repo"] == "acme/ppt-agents"
    assert params["source_ref"] == "release/1.0"
    assert params["source_commit"] == commit1
    assert "portable" not in params
    assert params["agent"] == "codex"
    with tarfile.open(fileobj=io.BytesIO(api.sent[-1].content)) as tf:
        files = {e.name: tf.extractfile(e).read() for e in tf if e.isfile()}
    assert files["CLAUDE.md"] == files["AGENTS.md"]
    assert "skills/pptx-engine/SKILL.md" in files
    assert _git(elsewhere, "remote") == ""

    # Commit v2 upstream and sync
    (agent_dir / "AGENTS.md").write_text("# Apple Keynote Style v2\nEven cleaner.\n", encoding="utf-8")
    _git(upstream, "add", ".")
    _git(upstream, "commit", "-q", "-m", "v2")
    commit2 = _git(upstream, "rev-parse", "HEAD")

    synced = se(["harness", "sync", "ppt-apple", "--json"], home=tmp_path, api=api, env=env)
    assert synced.code == 0, synced.err
    sync_params = dict(api.sent[-1].url.params)
    assert sync_params["base_version"] == "1"
    assert sync_params["source_commit"] == commit2
    assert sync_params["agent"] == "codex"


def _upstream(tmp_path: Path) -> tuple[Path, str]:
    upstream = tmp_path / "upstream-repo"
    (upstream / "agent").mkdir(parents=True)
    (upstream / "agent" / "AGENTS.md").write_text("# Agent\n", encoding="utf-8")
    _git(upstream, "init", "-q")
    return upstream, "agent"


def _commit(upstream: Path) -> None:
    _git(upstream, "add", ".")
    _git(upstream, "-c", "user.email=dev@superevolve.ai", "-c", "user.name=Dev", "commit", "-q", "-m", "v1")


def _recorded(source_repo: str, source_ref: str | None = None) -> dict:
    return {
        "workspace_id": "ws_home", "name": "agent", "latest_version": 1, "agent": "claude", "latest_sha256": "1" * 64,
        "source": "git_import", "source_repo": source_repo, "source_ref": source_ref, "source_subpath": "agent",
        "created_at": "2026-12-18T00:00:00Z", "updated_at": "2026-12-18T00:00:00Z",
    }


def test_se_harness_sync_fetches_only_github_and_never_runs_a_recorded_ref_as_a_git_option(tmp_path):
    # What sync fetches comes from the service, where any member of the workspace can record it.
    upstream, _subpath = _upstream(tmp_path)
    _commit(upstream)
    env = _github(tmp_path, upstream)
    ran = tmp_path / "ran"
    api = FakeApi({"GET /v1/harnesses/agent": httpx.Response(200, json=_recorded("acme/ppt-agents", f"--upload-pack=touch {ran}; git-upload-pack"))})
    injected = se(["harness", "sync", "agent", "--json"], home=tmp_path, api=api, env=env)
    # The ref is only ever looked up, never given to git fetch: no such branch or tag, nothing ran.
    assert injected.code == 2
    assert injected.error()["code"] == "invalid_input"
    assert "has no branch or tag named --upload-pack=" in injected.error()["message"]
    assert not ran.exists()

    for elsewhere in (str(upstream), f"file://{upstream}", "https://gitlab.com/acme/agents"):
        api = FakeApi({"GET /v1/harnesses/agent": httpx.Response(200, json=_recorded(elsewhere))})
        refused = se(["harness", "sync", "agent", "--json"], home=tmp_path, api=api, env=env)
        assert refused.error()["code"] == "invalid_input", elsewhere
        assert [request.method for request in api.sent] == ["GET"]


def test_se_harness_import_refuses_links_it_cannot_copy_and_an_address_with_a_token(tmp_path):
    upstream, subpath = _upstream(tmp_path)
    secret = tmp_path / "secret.txt"
    secret.write_text("not for upload", encoding="utf-8")
    env = _github(tmp_path, upstream)
    api = FakeApi()
    import_agent = ["harness", "import", "acme/ppt-agents", "--subpath", subpath, "--json"]

    (upstream / subpath / "notes.md").symlink_to(secret)
    _commit(upstream)
    linked = se(import_agent, home=tmp_path, api=api, env=env)
    assert linked.code == 2
    assert linked.error()["code"] == "invalid_input"
    assert linked.error()["message"].startswith("agent/notes.md in the repository links to")

    (upstream / subpath / "notes.md").unlink()
    (upstream / subpath / "loop").symlink_to(".")
    _commit(upstream)
    assert se(import_agent, home=tmp_path, api=api, env=env).error()["message"].startswith("agent/loop in the repository links to")

    token = se(["harness", "import", "https://x-access-token:ghp_secret@github.com/acme/agents", "--json"], home=tmp_path, api=api, env=env)
    assert token.error()["code"] == "invalid_input"
    assert "ghp_secret" not in token.err
    assert api.sent == []


def test_se_harness_import_refuses_an_agent_toml_that_names_no_single_driver(tmp_path):
    upstream, subpath = _upstream(tmp_path)
    (upstream / subpath / "agent.toml").write_text('driver = "portable"\n', encoding="utf-8")
    _commit(upstream)
    row = {
        "workspace_id": "ws_home", "name": "agent", "version": 1, "candidate_id": "a" * 16, "sha256": "1" * 64,
        "agent": "claude", "source": "git_import", "source_repo": "acme/ppt-agents", "source_ref": "HEAD",
        "source_commit": "c" * 40, "source_subpath": subpath, "message": "Imported", "snapshot_id": None,
        "publication_id": None, "created_by": "user:alice", "created_at": "2026-12-18T00:00:00Z", "created": True,
    }
    api = FakeApi({"POST /v1/harnesses/agent/versions": httpx.Response(201, json=row)})
    env = _github(tmp_path, upstream)

    refused = se(["harness", "import", "acme/ppt-agents", "--subpath", subpath, "--json"], home=tmp_path, api=api, env=env)
    assert refused.error()["code"] == "invalid_input"
    assert "portable" in refused.error()["message"]
    assert api.sent == []
    # Naming the driver on the command line imports it, files and all.
    named = se(["harness", "import", "acme/ppt-agents", "--subpath", subpath, "--agent", "claude"], home=tmp_path, api=api, env=env)
    assert named.code == 0, named.err
    assert dict(api.sent[-1].url.params)["agent"] == "claude"
    with tarfile.open(fileobj=io.BytesIO(api.sent[-1].content)) as tf:
        assert "AGENTS.md" in tf.getnames()


def _row(**more) -> dict:
    return {
        "workspace_id": "ws_home", "name": "agent", "version": 1, "candidate_id": "a" * 16, "sha256": "1" * 64,
        "agent": "claude", "source": "git_import", "source_repo": "acme/ppt-agents", "source_ref": "trunk",
        "source_commit": "c" * 40, "source_subpath": "agent", "message": "Imported", "snapshot_id": None,
        "publication_id": None, "created_by": "user:alice", "created_at": "2026-12-18T00:00:00Z", "created": True, **more,
    }


def _import(tmp_path: Path, env: dict[str, str], source: str, *more: str):
    api = FakeApi({"POST /v1/harnesses/agent/versions": httpx.Response(201, json=_row())})
    ran = se(["harness", "import", source, "--subpath", "agent", "--agent", "claude", *more, "--json"], home=tmp_path, api=api, env=env)
    return ran, (dict(api.sent[-1].url.params) if api.sent else None), api


def test_se_harness_import_records_the_ref_it_fetched(tmp_path):
    upstream, _subpath = _upstream(tmp_path)
    _git(upstream, "symbolic-ref", "HEAD", "refs/heads/trunk")
    _commit(upstream)
    first = _git(upstream, "rev-parse", "HEAD")
    _git(upstream, "tag", "trunk")
    (upstream / "agent" / "AGENTS.md").write_text("# Agent v2\n", encoding="utf-8")
    _commit(upstream)
    head = _git(upstream, "rev-parse", "HEAD")
    env = _github(tmp_path, upstream)

    # No ref: the default branch's name, not HEAD. A tag of the same name does not stand in for the branch.
    for source in ("acme/ppt-agents", "acme/ppt-agents@trunk"):
        ran, params, _api = _import(tmp_path, env, source)
        assert ran.code == 0, ran.err
        assert (params["source_ref"], params["source_commit"]) == ("trunk", head), source
    ran, params, _api = _import(tmp_path, env, f"acme/ppt-agents@{first}")
    assert ran.code == 0, ran.err
    assert (params["source_ref"], params["source_commit"]) == (first, first)

    # A remote HEAD that names no branch: the commit is recorded.
    _git(upstream, "checkout", "-q", "--detach")
    ran, params, _api = _import(tmp_path, env, "acme/ppt-agents")
    assert ran.code == 0, ran.err
    assert (params["source_ref"], params["source_commit"]) == (head, head)

    # A ref the repository does not have is the command line's mistake.
    ran, params, api = _import(tmp_path, env, "acme/ppt-agents@no-such-branch")
    assert ran.code == 2 and ran.error()["code"] == "invalid_input", ran.err
    assert ran.error()["message"] == "acme/ppt-agents has no branch or tag named no-such-branch"
    assert api.sent == []


def test_se_harness_git_failures_say_whose_they_are(tmp_path):
    upstream, _subpath = _upstream(tmp_path)
    _commit(upstream)
    # GitHub does not serve the repository: a dependency that failed, which may work later.
    unserved = _github(tmp_path, tmp_path / "nowhere")
    ran, _params, api = _import(tmp_path, unserved, "acme/ppt-agents")
    assert ran.code == 5 and ran.error()["code"] == "git_failed", ran.err
    assert api.sent == []
    # No git on this computer: its setup, not the service.
    no_git = tmp_path / "empty-bin"
    no_git.mkdir()
    ran, _params, api = _import(tmp_path, {**_github(tmp_path, upstream), "PATH": str(no_git)}, "acme/ppt-agents")
    assert ran.code == 2 and ran.error()["code"] == "git_unavailable", ran.err
    assert api.sent == []


def test_se_harness_import_takes_no_directory_that_links_out_or_into_git(tmp_path):
    upstream, _subpath = _upstream(tmp_path)
    outside = tmp_path / "private"
    outside.mkdir()
    (outside / "AGENTS.md").write_text("not for upload\n", encoding="utf-8")
    (upstream / "linked").symlink_to(outside)
    (upstream / "meta").symlink_to(".GIT")
    _commit(upstream)
    env = _github(tmp_path, upstream)
    for subpath in ("linked", ".git", ".git/refs", "meta", ".GIT"):
        api = FakeApi({"POST /v1/harnesses/x/versions": httpx.Response(201, json=_row(name="x"))})
        ran = se(["harness", "import", "acme/ppt-agents", "--subpath", subpath, "--name", "x", "--agent", "claude", "--json"], home=tmp_path, api=api, env=env)
        assert ran.code == 2 and ran.error()["code"] == "invalid_input", (subpath, ran.err)
        # .GIT is .git only where names ignore case (macOS); elsewhere it is no directory at all.
        if subpath in ("linked", ".git", ".git/refs") or (upstream / ".GIT").is_dir():
            assert "links out of it or into .git" in ran.error()["message"], subpath
        assert api.sent == [], subpath

    # A file link into .git under another case is refused like one out of the repository.
    (upstream / "agent" / "notes.md").symlink_to("../.GIT/config")
    _commit(upstream)
    ran, _params, api = _import(tmp_path, env, "acme/ppt-agents")
    assert ran.code == 2 and ran.error()["code"] == "invalid_input", ran.err
    assert ran.error()["message"].startswith("agent/notes.md in the repository links to")
    assert api.sent == []

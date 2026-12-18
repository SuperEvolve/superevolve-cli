"""Tests for public Agent Plaza CLI (se agents) and GitHub harness import/sync."""

import hashlib
import io
import subprocess
import tarfile
from pathlib import Path

import httpx

from se_fake import FakeApi, se


def _git(cwd: Path, *args: str) -> str:
    res = subprocess.run(["git", *args], cwd=cwd, text=True, capture_output=True, check=True)
    return res.stdout.strip()


def _plaza_agent(name="ppt-mckinsey", *, portable=True):
    return {
        "name": name,
        "latest_version": 1,
        "version_tag": "v1.0.0",
        "candidate_id": "a" * 16,
        "sha256": "b" * 64,
        "agent": "claude",
        "portable": portable,
        "compatible_drivers": ["claude", "codex", "opencode", "dsh"] if portable else ["claude"],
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
            "portable": True,
            "compatible_drivers": ["claude", "codex", "opencode", "dsh"],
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
        "portable": True,
        "compatible_drivers": ["claude", "codex", "opencode", "dsh"],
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
        "GET /v1/harnesses/plaza": httpx.Response(200, json={"agents": [agent]}),
        "GET /v1/harnesses/plaza/ppt-mckinsey": httpx.Response(200, json=detail),
        "POST /v1/harnesses/plaza/ppt-mckinsey/clone": httpx.Response(201, json=cloned_row),
    })

    listed = se(["agents", "list", "--category", "演示", "--portable", "--json"], home=tmp_path, api=api)
    assert listed.code == 0, listed.err
    assert len(listed.json()["agents"]) == 1

    shown = se(["agents", "show", "ppt-mckinsey", "--json"], home=tmp_path, api=api)
    assert shown.code == 0, shown.err
    assert shown.json()["name"] == "ppt-mckinsey"

    cloned = se(["agents", "clone", "ppt-mckinsey", "--as", "my-ppt", "--agent", "codex", "--json"], home=tmp_path, api=api)
    assert cloned.code == 0, cloned.err
    assert cloned.json()["agent"] == "codex"
    assert cloned.json()["source"] == "plaza_clone"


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
    (agent_dir / "agent.toml").write_text('driver = "portable"\nuses_skills = ["pptx-engine"]\n', encoding="utf-8")

    _git(upstream, "add", ".")
    _git(upstream, "commit", "-q", "-m", "v1")
    commit1 = _git(upstream, "rev-parse", "HEAD")

    v1_row = {
        "workspace_id": "ws_home", "name": "ppt-apple", "version": 1, "candidate_id": "a" * 16, "sha256": "1" * 64,
        "agent": "claude", "portable": True, "source": "git_import",
        "source_repo": str(upstream), "source_ref": "HEAD", "source_commit": commit1, "source_subpath": "agents/ppt-apple",
        "message": "Imported", "snapshot_id": None, "publication_id": None,
        "created_by": "user:alice", "created_at": "2026-12-18T00:00:00Z", "created": True,
    }
    v2_row = {**v1_row, "version": 2, "sha256": "2" * 64}
    harness_desc = {
        "workspace_id": "ws_home", "name": "ppt-apple", "latest_version": 1, "agent": "claude", "portable": True,
        "latest_sha256": "1" * 64, "source": "git_import",
        "source_repo": str(upstream), "source_ref": "HEAD", "source_commit": commit1, "source_subpath": "agents/ppt-apple",
        "created_at": "2026-12-18T00:00:00Z", "updated_at": "2026-12-18T00:00:00Z", "versions": [v1_row],
    }

    api = FakeApi({
        "POST /v1/harnesses/ppt-apple/versions": [
            httpx.Response(201, json=v1_row),
            httpx.Response(201, json=v2_row),
        ],
        "GET /v1/harnesses/ppt-apple": httpx.Response(200, json=harness_desc),
    })

    imp = se(["harness", "import", str(upstream), "--subpath", "agents/ppt-apple", "--json"], home=tmp_path, api=api)
    assert imp.code == 0, imp.err
    params = dict(api.sent[-1].url.params)
    assert params["source"] == "git_import"
    assert params["source_commit"] == commit1
    assert params["portable"] == "true"
    assert params["agent"] == "claude"
    with tarfile.open(fileobj=io.BytesIO(api.sent[-1].content)) as tf:
        names = {e.name for e in tf if e.isfile()}
    assert "AGENTS.md" in names
    assert "skills/pptx-engine/SKILL.md" in names

    # Commit v2 upstream and sync
    (agent_dir / "AGENTS.md").write_text("# Apple Keynote Style v2\nEven cleaner.\n", encoding="utf-8")
    _git(upstream, "add", ".")
    _git(upstream, "commit", "-q", "-m", "v2")
    commit2 = _git(upstream, "rev-parse", "HEAD")

    synced = se(["harness", "sync", "ppt-apple", "--json"], home=tmp_path, api=api)
    assert synced.code == 0, synced.err
    sync_params = dict(api.sent[-1].url.params)
    assert sync_params["base_version"] == "1"
    assert sync_params["source_commit"] == commit2

"""The repository is both a plugin marketplace and the installable SE plugin."""
import json
import os
import tomllib
from pathlib import Path

from superevolve import __version__

ROOT = Path(__file__).resolve().parents[1]


def test_plugin_and_cli_ship_together():
    assert __version__ == tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    for manifest in ("plugin.json", ".codex-plugin/plugin.json", ".claude-plugin/plugin.json"):
        plugin = json.loads((ROOT / manifest).read_text())
        assert (plugin["name"], plugin["version"]) == ("se", __version__)
    for path in (".agents/plugins/marketplace.json", ".claude-plugin/marketplace.json"):
        catalog = json.loads((ROOT / path).read_text())
        assert catalog["name"] == "superevolve"
        entry, = catalog["plugins"]
        assert entry["name"] == "se"
        assert entry["source"] in ("./", {"source": "local", "path": "./"})
    assert os.access(ROOT / "bin/se", os.X_OK)
    expected_skills = (
        "se-cli",
        "superevolve-benchmark",
        "superevolve-eval",
        "superevolve-evolve",
        "superevolve-starter-benchmark",
    )
    assert sorted(p.name for p in (ROOT / "skills").iterdir() if p.is_dir()) == list(expected_skills)
    for name in expected_skills:
        assert f"name: {name}" in (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
    # The wheel/PyInstaller packaged copy must stay byte-for-byte identical to ROOT / "skills".
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import sync_skills
    assert sync_skills.check(), "src/superevolve/_builtin/skills/ drifted from skills/: run python scripts/sync_skills.py"


def test_binary_workers_and_sign_in_entries_use_the_plugin_executable(tmp_path, monkeypatch):
    import plistlib
    import sys

    import pytest

    from superevolve import autostart, install
    from superevolve.errors import CliError
    from superevolve.workers import worker_command

    program = str(tmp_path / "plugin cache/bin/se")
    store = tmp_path / "agent settings"
    assert worker_command("presence", program) == [program, "-I", "-m", "superevolve.presence"]
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert worker_command("bridge", program) == [program, "--se-worker-bridge"]
    for system in ("darwin", "linux", "win32"):
        entry = autostart.install(tmp_path, store, {}, program, system)
        if system == "darwin":
            assert plistlib.loads(entry.read_bytes())["ProgramArguments"] == [program, "--se-worker-presence", "--resume", str(store)]
        else:
            assert program in entry.read_text() and "--se-worker-presence" in entry.read_text()
        assert autostart.remove(tmp_path, system)
    with pytest.raises(CliError) as error:
        install.where()
    assert error.value.code == "update_plugin"

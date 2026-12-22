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
    assert "name: se-cli" in (ROOT / "skills/se-cli/SKILL.md").read_text()

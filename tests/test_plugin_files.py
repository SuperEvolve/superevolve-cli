import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
plugin = runpy.run_path(str(ROOT / "scripts/plugin_files.py"))


def test_plugin_only_copies_reviewed_content(tmp_path):
    source = tmp_path / "source"
    dest = tmp_path / "dest"
    copy = plugin["copy_skills"]
    copy(ROOT, source)
    (source / "skills/se-cli/.env").write_text("private")
    (source / "skills/se-cli/scripts/extra.py").write_text("pass")
    copy(source, dest)
    assert {p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()} == set(plugin["FILES"])
    assert {p.parent.name for p in dest.rglob("SKILL.md")} == {
        "se-cli", "superevolve-benchmark", "superevolve-eval", "superevolve-evolve", "superevolve-starter-benchmark", "superevolve-table",
    }
    assert {p.relative_to(ROOT).as_posix() for p in (ROOT / "skills").rglob("*.md")} <= set(plugin["FILES"])  # None is left behind.
    entry = source / "skills/se-cli/SKILL.md"
    entry.unlink()
    entry.symlink_to(ROOT / "skills/se-cli/SKILL.md")
    with pytest.raises(ValueError, match="linked"):
        copy(source, tmp_path / "rejected")

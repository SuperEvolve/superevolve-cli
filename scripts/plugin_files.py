"""The complete list of public plugin instructions and their supporting files."""
import shutil
from pathlib import Path

SKILLS = ("se-cli", "superevolve-benchmark", "superevolve-eval", "superevolve-evolve", "superevolve-starter-benchmark", "superevolve-table")
# The pages a skill has read when they are needed, so that the skill itself stays short enough to be read whole.
PAGES = {
    "superevolve-benchmark": ("autobench", "design", "questions", "task-format", "trajectories", "versions"),
    "superevolve-eval": ("agents", "options", "own-model", "skill-run"),
    "superevolve-evolve": ("acceptance", "options"),
    "superevolve-table": ("format", "history", "import"),
}
FILES = tuple(f"skills/{name}/SKILL.md" for name in SKILLS) + tuple(
    f"skills/{name}/references/{page}.md" for name, pages in PAGES.items() for page in pages) + ("skills/se-cli/scripts/preview.py",)


def check_skills(root: Path):
    for relative in FILES:
        path = root / relative
        if not path.is_file() or any(part.is_symlink() for part in [path, *path.parents] if part != root and root in part.parents):
            raise ValueError(f"missing or linked plugin file: {relative}")
        if path.name == "SKILL.md":
            header = path.read_text(encoding="utf-8").split("---", 2)
            if len(header) != 3 or f"name: {path.parent.name}" not in header[1].splitlines() or not header[2].strip():
                raise ValueError(f"invalid skill: {relative}")


def copy_skills(source: Path, dest: Path):
    check_skills(source)
    for relative in FILES:
        (dest / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, dest / relative)

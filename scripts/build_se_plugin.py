"""Assemble the SE plugin from the CLI wheel and shared SE skills."""
import argparse
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--shared-skills", type=Path, help="Optional shared skills directory from agent-packages")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    dest = args.out.resolve()
    if dest.exists():
        parser.error("Choose a new destination")
    shutil.copytree(ROOT / "plugin", dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    # Claude Code loads plugin skills, while Molt consumes the root instructions.
    skill = dest / "skills/se-cli/SKILL.md"
    instructions = dest / "CLAUDE.md"
    skill.write_text(skill.read_text() + "\n" + instructions.read_text())
    instructions.unlink()
    for name in (("benchmark", "eval", "evolve") if args.shared_skills else ()):
        skill = "superevolve-" + name
        shutil.copytree(args.shared_skills / skill, dest / "skills" / skill)
    subprocess.run(["uv", "build", "--wheel", "--out-dir", str(dest / "dist")], cwd=ROOT, check=True)
    shutil.make_archive(str(dest), "zip", dest.parent, dest.name)


if __name__ == "__main__":
    main()

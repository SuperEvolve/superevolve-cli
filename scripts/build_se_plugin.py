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
    dest.mkdir(parents=True)
    for name in ("plugin.json", "LICENSE", "NOTICE"):
        shutil.copy2(ROOT / name, dest / name)
    for name in (".codex-plugin", ".claude-plugin", "bin", "skills"):
        shutil.copytree(ROOT / name, dest / name, ignore=shutil.ignore_patterns(
            "marketplace.json", "__pycache__", "*.pyc", ".DS_Store"))
    for name in (("benchmark", "eval", "evolve") if args.shared_skills else ()):
        skill = "superevolve-" + name
        shutil.copytree(args.shared_skills / skill, dest / "skills" / skill)
    subprocess.run(["uv", "build", "--wheel", "--out-dir", str(dest / "dist")], cwd=ROOT, check=True)
    shutil.make_archive(str(dest), "zip", dest.parent, dest.name)


if __name__ == "__main__":
    main()

"""Assemble the SE plugin from the CLI wheel and built-in SE skills."""
import argparse
import shutil
import subprocess
from pathlib import Path

from plugin_files import copy_skills

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    dest = args.out.resolve()
    if dest.exists():
        parser.error("Choose a new destination")
    dest.mkdir(parents=True)
    for name in ("plugin.json", "LICENSE", "NOTICE"):
        shutil.copy2(ROOT / name, dest / name)
    for name in (".codex-plugin", ".claude-plugin", "bin"):
        shutil.copytree(ROOT / name, dest / name, ignore=shutil.ignore_patterns(
            "marketplace.json", "__pycache__", "*.pyc", ".DS_Store"))
    copy_skills(ROOT, dest)
    (dest / "src/superevolve").mkdir(parents=True)
    shutil.copy2(ROOT / "src/superevolve/icon.png", dest / "src/superevolve")
    subprocess.run(["uv", "build", "--wheel", "--out-dir", str(dest / "dist")], cwd=ROOT, check=True)
    shutil.make_archive(str(dest), "zip", dest.parent, dest.name)


if __name__ == "__main__":
    main()

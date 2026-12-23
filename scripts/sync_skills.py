"""Keep src/superevolve/_builtin/skills in sync with skills/ at the repository root.

    python scripts/sync_skills.py           copy skills/ into src/superevolve/_builtin/skills/
    python scripts/sync_skills.py --check   exit 1 when the packaged copy drifts from skills/

The repository root holds `skills/` so Claude Code / Codex plugin marketplaces and `build_binary.py`
load them directly; `src/superevolve/_builtin/skills/` ships the exact same files inside Python
wheels (`uv_build`) and PyInstaller builds (`--collect-data superevolve`) so `se skill install`
works offline and stays version-locked to the installed CLI.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "skills"
DEST = ROOT / "src" / "superevolve" / "_builtin" / "skills"
IGNORED = {"__pycache__", ".DS_Store"}


def _snapshot(directory: Path) -> dict[str, bytes]:
    if not directory.is_dir():
        return {}
    files: dict[str, bytes] = {}
    for path in sorted(directory.rglob("*")):
        if any(part in IGNORED for part in path.parts) or path.suffix in (".pyc", ".pyo"):
            continue
        if path.is_file():
            files[path.relative_to(directory).as_posix()] = path.read_bytes()
    return files


def sync() -> None:
    if DEST.exists():
        shutil.rmtree(DEST)
    DEST.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(SOURCE, DEST, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".DS_Store"))


def check() -> bool:
    return _snapshot(SOURCE) == _snapshot(DEST)


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync skills/ into src/superevolve/_builtin/skills/.")
    parser.add_argument("--check", action="store_true", help="exit 1 when src/superevolve/_builtin/skills/ is out of step")
    args = parser.parse_args()
    if args.check:
        if not check():
            print("src/superevolve/_builtin/skills/ is out of step with skills/: run python scripts/sync_skills.py", file=sys.stderr)
            return 1
        return 0
    sync()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

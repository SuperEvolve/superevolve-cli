"""Verify and run a package built locally by build_binary.py."""
import hashlib
import os
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path


def verify(directory):
    checksum, = directory.glob("se-*.sha256")
    archive = checksum.with_suffix("")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if checksum.read_text(encoding="ascii").strip() != f"{digest}  {archive.name}":
        raise ValueError("checksum mismatch")
    with tempfile.TemporaryDirectory(prefix="plugin test ") as tmp:
        if archive.suffix == ".zip":
            with zipfile.ZipFile(archive) as z:
                z.extractall(tmp)
        else:
            with tarfile.open(archive) as tar:
                tar.extractall(tmp, filter="data")
        root, = Path(tmp).iterdir()
        for file in ("plugin.json", ".codex-plugin/plugin.json", ".claude-plugin/plugin.json",
                     ".agents/plugins/marketplace.json", ".claude-plugin/marketplace.json", "skills/se-cli/SKILL.md"):
            if not (root / file).is_file():
                raise ValueError(f"missing plugin component: {file}")
        exe = root / "bin" / ("se.exe" if os.name == "nt" else "se")
        version = subprocess.check_output([exe, "--version"], text=True).strip()
        if not archive.name.startswith("se-" + version.removeprefix("se ") + "-"):
            raise ValueError("version mismatch")
        subprocess.run([sys.executable, Path(__file__).with_name("test_binary.py"), exe], check=True)


if __name__ == "__main__":
    verify(Path(sys.argv[1]))

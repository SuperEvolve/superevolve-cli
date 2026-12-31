"""Verify and run a package built locally by build_binary.py."""
import hashlib
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

from plugin_files import FILES, check_skills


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
                     ".agents/plugins/marketplace.json", ".claude-plugin/marketplace.json"):
            if not (root / file).is_file():
                raise ValueError(f"missing plugin component: {file}")
        interface = json.loads((root / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))["interface"]
        for key in ("composerIcon", "logo"):
            if not (root / interface[key]).is_file():
                raise ValueError(f"missing plugin icon: {interface[key]}")
        check_skills(root)
        if {p.relative_to(root).as_posix() for p in (root / "skills").rglob("*") if p.is_file()} != set(FILES):
            raise ValueError("unexpected plugin skill files")
        exe = root / "bin" / ("se.exe" if os.name == "nt" else "se")
        version = subprocess.check_output([exe, "--version"], text=True).strip()
        if not archive.name.startswith("se-" + version.removeprefix("se ") + "-"):
            raise ValueError("version mismatch")
        source = Path(__file__).resolve().parents[1]
        for name in FILES:
            if (root / name).read_bytes() != (source / name).read_bytes():
                raise ValueError(f"stale plugin file: {name}")
        panel, = (root / "bin").rglob("panel.zip")
        if panel.read_bytes() != (source / "src/superevolve/panel.zip").read_bytes():
            raise ValueError("panel bundle mismatch")
        for args in (("eval", "table"), ("agent", "skills"), ("benchmark", "author", "start"), ("eval", "run"), ("evolve", "accept", "install")):
            subprocess.run([exe, *args, "--help"], check=True, stdout=subprocess.DEVNULL)
        subprocess.run([sys.executable, Path(__file__).with_name("test_binary.py"), exe], check=True)
        if sys.platform == "linux":
            subprocess.run([sys.executable, Path(__file__).with_name("test_se_plugin.py"), root], check=True)


if __name__ == "__main__":
    verify(Path(sys.argv[1]))

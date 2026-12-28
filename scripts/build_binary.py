"""Build a self-contained SE marketplace for the current host, including native dependencies."""
import argparse
import hashlib
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
from pathlib import Path

from plugin_files import copy_skills

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    system = {"darwin": "macos", "linux": "linux", "win32": "windows"}[sys.platform]
    cpu = {"amd64": "x86_64", "x86_64": "x86_64", "aarch64": "arm64", "arm64": "arm64"}[platform.machine().lower()]
    name = f"se-{version}-{system}-{cpu}"
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        subprocess.run([
            sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir", "--noupx",
            "--name", "se", "--distpath", str(work / "dist"), "--workpath", str(work / "build"),
            "--specpath", tmp, "--collect-data", "superevolve", "--collect-data", "superevolve_redaction",
            "--collect-submodules", "websockets", "--hidden-import", "socksio", "scripts/se_binary.py",
        ], cwd=ROOT, check=True)
        package = work / name
        package.mkdir()
        (work / "dist/se").rename(package / "bin")
        for filename in ("LICENSE", "NOTICE", "plugin.json"):
            shutil.copy2(ROOT / filename, package / filename)
        for folder in (".agents/plugins", ".claude-plugin", ".codex-plugin"):
            shutil.copytree(ROOT / folder, package / folder, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        copy_skills(ROOT, package)
        # The icon ships inside the program: hosted sandboxes refuse any other file beside it.
        manifest = package / ".codex-plugin/plugin.json"
        text = manifest.read_text(encoding="utf-8")
        manifest.write_text(text.replace("./src/superevolve/icon.png", "./bin/_internal/superevolve/icon.png"), encoding="utf-8")
        if system == "windows":
            archive = Path(shutil.make_archive(str(out / name), "zip", work, name))
        else:
            archive = out / (name + ".tar.gz")
            with tarfile.open(archive, "w:gz") as tar:
                tar.add(package, arcname=name)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        (out / (archive.name + ".sha256")).write_text(f"{digest}  {archive.name}\n", encoding="ascii")
        print(archive)


if __name__ == "__main__":
    main()

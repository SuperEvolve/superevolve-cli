"""Pack the built standalone SuperEvolve panel, never the console or data files.

Run in super-evolve/web: pnpm exec vite build --mode se-panel --outDir dist-panel --emptyOutDir
Then here: python scripts/bundle_panel.py /path/to/super-evolve/web/dist-panel
"""

import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pack(directory: Path) -> None:
    page = directory / "console/panel.html"
    html = page.read_text(encoding="utf-8")
    if 'name="superevolve-panel"' not in html or 'href="https:' in html or 'src="https:' in html or (directory / "index.html").exists():
        raise ValueError("Expected a standalone, offline se-panel build")
    files = [page, *sorted((page.parent / "assets").iterdir())]
    if len([file for file in files if re.fullmatch(r"panel-.*\.js", file.name)]) != 1:
        raise ValueError("Expected one build: empty the folder first")
    target = ROOT / "src/superevolve/panel.zip"
    with zipfile.ZipFile(target.with_suffix(".tmp"), "w") as archive:
        for file in files:
            if file.is_symlink() or (file != page and not re.fullmatch(r"[\w.-]+\.(js|css|woff2|svg|png)", file.name)):
                raise ValueError(file.name)
            info = zipfile.ZipInfo(file.relative_to(directory).as_posix())
            archive.writestr(info, file.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    target.with_suffix(".tmp").replace(target)


if __name__ == "__main__":
    pack(Path(sys.argv[1]))

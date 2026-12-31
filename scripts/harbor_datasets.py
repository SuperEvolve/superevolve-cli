"""How much of the data sets published for Harbor a comparison reads by itself, and what it leaves to be read.

    .venv/bin/python scripts/harbor_datasets.py [--each 2] [--keep DIR]

Looks at a few tasks of each data set in github.com/harbor-framework/harbor-datasets. Only text is fetched and nothing
of it is run. The texts are not to be copied into this repository: a shape met here that is not read gets a case of its
own in tests/cli/test_harbor_shapes.py. Ends with 1 when a task cannot be read at all."""

from __future__ import annotations

import argparse
import collections
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from superevolve.comparison_evals import about_task, judged, solved

REPOSITORY = "harbor-framework/harbor-datasets"
TEXT = re.compile(r"/(?:tests|solution|steps)/.*\.(?:sh|py|md|txt|json|toml|csv|patch|diff)$|/(?:task\.toml|instruction\.md)$")


def git(at: Path, *words: str) -> str:
    return subprocess.run(["git", "-c", "core.quotepath=off", *words], cwd=at, check=True, capture_output=True, text=True).stdout


def fetch(into: Path, each: int) -> None:
    clone = into / "clone"
    if not clone.exists():
        git(into, "clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout", f"https://github.com/{REPOSITORY}", "clone")
    tasks: dict[str, dict[str, list[str]]] = collections.defaultdict(lambda: collections.defaultdict(list))
    for path in git(clone, "ls-tree", "-r", "--name-only", "HEAD", "datasets").splitlines():
        parts = path.split("/")
        if len(parts) > 3:
            tasks[parts[1]][parts[2]].append(path)
    wanted = []
    for found in tasks.values():
        whole = [name for name, paths in sorted(found.items()) if any(path.endswith("/task.toml") for path in paths)]
        for name in whole[:: max(1, len(whole) // each)][:each]:
            wanted += [path for path in found[name] if TEXT.search(path)][:20]
    commit = git(clone, "rev-parse", "HEAD").strip()

    def one(path: str) -> bool:
        place = into / path
        if not place.exists():
            try:
                with urllib.request.urlopen(f"https://raw.githubusercontent.com/{REPOSITORY}/{commit}/{urllib.parse.quote(path)}", timeout=10) as answer:
                    body = answer.read(1 << 20)
            except (urllib.error.URLError, TimeoutError):
                return False
            place.parent.mkdir(parents=True, exist_ok=True)
            place.write_bytes(body)
        return True

    with ThreadPoolExecutor(24) as pool:
        print(f"{sum(pool.map(one, wanted))} of {len(wanted)} files fetched")


def main() -> int:
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("--each", type=int, default=2, help="tasks of each data set")
    options.add_argument("--keep", type=Path, help="keep what is fetched here, and use it again")
    given = options.parse_args()
    warnings.simplefilter("ignore", SyntaxWarning)
    with tempfile.TemporaryDirectory() as scratch:
        into = given.keep or Path(scratch)
        into.mkdir(parents=True, exist_ok=True)
        fetch(into, given.each)
        read: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0, 0])
        broken = []
        for task in sorted(path.parent for path in (into / "datasets").glob("*/*/task.toml")):
            try:
                asked, answer, items = about_task(task).get("task"), solved(task), judged(task, [({}, None)], {})[0]
            except Exception as error:  # noqa: BLE001 - every one that breaks is to be named
                broken.append(f"{task.parent.name}/{task.name}: {error!r}")
                continue
            if not asked:
                broken.append(f"{task.parent.name}/{task.name}: no assignment")
            for at, there in enumerate((True, answer, items)):
                read[task.parent.name][at] += bool(there)
    for name, (tasks, answers, listed) in sorted(read.items()):
        print(f"{name:32} tasks {tasks}  answer {answers}  written criteria {listed}")
    print(f"{len(read)} data sets; answers read in {sum(bool(one[1]) for one in read.values())}")
    print("\n".join(broken) or "every assignment was read")
    return bool(broken)


if __name__ == "__main__":
    raise SystemExit(main())

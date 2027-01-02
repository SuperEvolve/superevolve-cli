"""Write the cases of tests/cases/tables.py as `se` keeps them, for the service and the console to read the same ones:

    uv run python scripts/table_cases.py <SuperMono>/super-eval/api/src/db-tests/table-cases.json"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).parents[1]

with tempfile.TemporaryDirectory() as into:
    subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/cli/test_table_cases.py"], cwd=ROOT, env={**os.environ, "TABLE_CASES_OUT": into}, check=True)
    kept = {one.stem: json.loads(one.read_text()) for one in sorted(Path(into).glob("*.json"))}
Path(sys.argv[1]).write_text(json.dumps(kept, ensure_ascii=False, indent=1) + "\n")

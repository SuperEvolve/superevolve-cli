"""Run local preview + localized task generation against a built plugin."""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CASES = [
    ("billing", "月末账单发票核对，每次改版全量回归。", "zh", False),
    ("support", "Compare two support agents on all cases, no split.", "en", False),
    ("warehouse", "仓库库存盘点，对比版本，不切分。", "zh", False),
    ("contracts", "Contract review with independent acceptance checks.", "en", True),
    ("novels", "都市网文审核，保留验收集用于智能体进化。", "zh", True),
    ("code", "Build a holdout for code repair regression and evolution.", "en", True),
    ("translation", "用英文出题，电商翻译全量评测。", "en", False),
    ("education", "Create tasks in Chinese for a tutoring regression.", "zh", False),
    ("reviews", "用中文写餐饮点评，用于全量对比。", "zh", False),
    ("returns", "退货客服的全量回归，不需要验收集。", "zh", False),
    ("reports", "Write the reports in English for a weekly comparison.", "en", False),
    ("search", "Product search regression without a holdout.", "en", False),
]


def run(root):
    failed = []
    start = time.monotonic()
    for name, request, language, reserve in CASES:
        with tempfile.TemporaryDirectory(prefix="se test ") as tmp:
            work = Path(tmp)
            (work / "request.txt").write_text(request)
            subprocess.run([sys.executable, root / "skills/se-cli/scripts/preview.py", "request.txt",
                            "result.json", "sample", "--title", "QA", "--driver", "claude",
                            "--cli", root / "bin/se"], cwd=work, check=True, stdout=subprocess.DEVNULL)
            result = json.loads((work / "result.json").read_text())
            ratios = {"train": .6, "dev": .2, "test": .2} if reserve else {"train": 1}
            marker = "整数" if language == "zh" else "integers"
            if result != {"language": language, "ratios": ratios} or marker not in (work / "sample/instruction.md").read_text():
                failed.append(name)
    print(json.dumps(dict(tasks=len(CASES), failed=failed, seconds=round(time.monotonic()-start, 2))))
    return bool(failed)


if __name__ == "__main__":
    sys.exit(run(Path(sys.argv[1]).resolve()))

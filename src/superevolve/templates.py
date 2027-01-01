"""The task `se benchmark init` writes: a complete Harbor task that runs on the default runtime and
passes `se benchmark check` as it is, to be replaced file by file with the author's own. It sums the
integers of an input file (checked exactly) and explains how in one sentence (judged by a model
through SuperEval's managed judge). The instruction and the descriptions are prose for a person, in
the language se speaks; the rest is the same everywhere.

What it relies on, as SuperEval runs a task (super-eval/harbor, Harbor 0.26): a task without a
Dockerfile or docker_image runs on the runtime, with the files of environment/ put in the
[environment] workdir, which is also where every command of the task runs; a prepared environment
(environment/se-environment.json) puts them in /app too. The verifier's judge variables are filled in
per trial only when each names itself ("${OPENAI_API_KEY}"); the runtime has python3 (SuperEval's own
metric scripts run on it)."""

from __future__ import annotations

from .i18n import _

ENVIRONMENT_FILE = "environment/se-environment.json"


def task_files() -> dict[str, str]:
    return {
        "task.toml": """version = "1.0"
# What the agent writes is gone when a run is over, unless it is listed here. The table shows these files.
artifacts = [
  { source = "/app/output.txt", destination = "output.txt" },
  { source = "/app/explanation.txt", destination = "explanation.txt" },
]

[metadata]
reward_type = "continuous"
difficulty = "easy"
category = "example"
tags = ["example"]

[agent]
timeout_sec = 300.0

[verifier]
timeout_sec = 120.0

# The model that judges the explanation (tests/judge.py). SuperEval fills these in for each trial:
# its model gateway's address, a key that expires with the trial, and the model it judges with.
# Each must name itself as written here; a task cannot bring its own address, key or model.
# For the Anthropic API instead, use ANTHROPIC_API_KEY and ANTHROPIC_BASE_URL the same way.
[verifier.env]
OPENAI_API_KEY = "${OPENAI_API_KEY}"
OPENAI_BASE_URL = "${OPENAI_BASE_URL}"
JUDGE_MODEL = "${JUDGE_MODEL}"

# No Dockerfile: the files in environment/ are put in /app on the default runtime, and every
# command of the task runs there.
[environment]
workdir = "/app"
""",
        "instruction.md": _("Read the integers in `/app/input.txt` (one per line) and write their sum, as a single integer followed by a newline, "
                            "to `/app/output.txt`. Then write one sentence to `/app/explanation.txt` saying how you found the sum.\n"),
        "environment/input.txt": "3\n5\n7\n",
        "solution/solve.sh": """#!/usr/bin/env bash
set -euo pipefail

awk '{ sum += $1 } END { print sum }' /app/input.txt > /app/output.txt
echo """ + '"' + _("I added the integers in /app/input.txt, one per line, with awk: 3 + 5 + 7 = 15.") + '"' + """ > /app/explanation.txt
""",
        "tests/test.sh": """#!/usr/bin/env bash
# The sum is checked exactly: a wrong sum scores 0 and no model is asked. A right sum scores 0.5,
# and 1 when the judge model accepts the explanation. When the judge cannot be asked, this script
# fails without a score, so the trial shows a grading error instead of a made-up score.
set -euo pipefail

mkdir -p /logs/verifier
if [ "$(cat /app/output.txt 2>/dev/null)" != "$(cat /tests/expected.txt)" ]; then
  echo 0 > /logs/verifier/reward.txt
  exit 0
fi
verdict=NO
if [ -s /app/explanation.txt ]; then
  verdict=$(python3 /tests/judge.py /app/explanation.txt)
fi
if [ "$verdict" = YES ]; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0.5 > /logs/verifier/reward.txt
fi
""",
        "tests/judge.py": '''"""Asks the judge model whether the explanation says how the sum was found, and prints YES or NO.

OPENAI_BASE_URL, OPENAI_API_KEY and JUDGE_MODEL come from task.toml [verifier.env], filled in by
SuperEval for each trial. A failed request or an answer that is neither YES nor NO ends this script
with an error."""

import json
import os
import re
import sys
import urllib.request

explanation = open(sys.argv[1], encoding="utf-8").read().strip()
question = (
    "A task asked for the sum of the integers in a file, and for one sentence saying how the sum was found. "
    "This is the sentence:\\n\\n" + explanation + "\\n\\nDoes it say how the sum was found? Answer with one word: YES or NO."
)
request = urllib.request.Request(
    os.environ["OPENAI_BASE_URL"].rstrip("/") + "/chat/completions",
    data=json.dumps({"model": os.environ["JUDGE_MODEL"], "messages": [{"role": "user", "content": question}]}).encode(),
    headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"], "Content-Type": "application/json", "User-Agent": "se-task-judge/1"},
)
with urllib.request.urlopen(request, timeout=60) as response:
    answer = json.load(response)["choices"][0]["message"]["content"]
verdict = re.search(r"\\b(YES|NO)\\b", answer.upper())
if verdict is None:
    sys.exit(f"the judge answered neither YES nor NO: {answer[:200]!r}")
print(verdict[1])
''',
        "tests/expected.txt": "15\n",
    }


def descriptions() -> dict[str, str]:
    return {
        "task.toml": _("task settings: time limits, the judge model's variables, and the [metadata] used for stratified splits"),
        "instruction.md": _("the task as the agent is given it"),
        "environment/": _("the input files, put in /app on the default runtime (no image of its own)"),
        "solution/solve.sh": _("optional reference solution (when provided, Oracle must score > 0; < 0.2 warns with exemption for open-ended/subjective tasks; NOP must score 0)"),
        "tests/test.sh": _("the verifier script; it checks the sum and writes the score to /logs/verifier/reward.txt"),
        "tests/judge.py": _("asks the judge model whether the explanation holds"),
    }

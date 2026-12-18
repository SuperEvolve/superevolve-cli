"""The task `se init` writes: a complete Harbor task that passes `se check` as it is (it sums the
integers of an input file), to be replaced file by file with the author's own. The instruction and
the descriptions are prose for a person, in the language se speaks; the rest is the same everywhere."""

from __future__ import annotations

from .i18n import _


def task_files() -> dict[str, str]:
    return {
        "task.toml": """version = "1.0"

[metadata]
difficulty = "easy"
category = "example"
tags = ["example"]

[agent]
timeout_sec = 300.0

[verifier]
timeout_sec = 120.0

[environment]
build_timeout_sec = 600.0
""",
        "instruction.md": _("Read the integers in `/app/input.txt` (one per line) and write their sum, as a single integer followed by a newline, "
                            "to `/app/output.txt`.\n"),
        # A trial needs bash, git, tmux, curl and ps in the task's image (SuperEval's image builder
        # refuses a base without them).
        "environment/Dockerfile": """FROM python:3.12.13-slim-bookworm

RUN apt-get update \\
    && apt-get install -y --no-install-recommends git tmux curl procps \\
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY input.txt /app/input.txt
""",
        "environment/input.txt": "3\n5\n7\n",
        "solution/solve.sh": """#!/usr/bin/env bash
set -euo pipefail

awk '{ sum += $1 } END { print sum }' /app/input.txt > /app/output.txt
""",
        "tests/test.sh": """#!/usr/bin/env bash
set -uo pipefail

mkdir -p /logs/verifier
if [ "$(cat /app/output.txt 2>/dev/null)" = "$(cat /tests/expected.txt)" ]; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
""",
        "tests/expected.txt": "15\n",
    }


def descriptions() -> dict[str, str]:
    return {
        "task.toml": _("task settings: time limits, resources, and the [metadata] used for stratified splits"),
        "instruction.md": _("the task as the agent is given it"),
        "environment/": _("the task image: its Dockerfile and the input files put into the sandbox"),
        "solution/solve.sh": _("the reference solution (Oracle must score at least 0.2, NOP must score 0)"),
        "tests/test.sh": _("the verifier script; it writes the score to /logs/verifier/reward.txt"),
    }

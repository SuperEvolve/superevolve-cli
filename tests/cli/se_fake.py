"""A fake API the tests answer by route, recording each request, and a way to run `se` against it."""

from __future__ import annotations

import io
import json
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from superevolve import cli as se_cli
from superevolve.cli import main
from superevolve_sdk import Patience, Retry

API = "https://api.test"
KEY = "sk-live-0123456789abcdef"
# The client's own tries and a wait's patience, as they are but in milliseconds.
QUICK_RETRY = Retry(attempts=3, delay=0.001)
QUICK_PATIENCE = Patience(seconds=0.05, delay=0.001, max_delay=0.01)

Answer = httpx.Response | dict | Callable[[httpx.Request], httpx.Response | dict]


def dropped(request: httpx.Request) -> httpx.Response:
    """An answer that never comes: the connection drops before it."""
    raise httpx.ConnectError("connection reset")


class CutBody(httpx.AsyncByteStream):
    """A body that gives these bytes, then is cut as a dropped connection is."""

    def __init__(self, data: bytes) -> None:
        self._data = data

    async def __aiter__(self):
        yield self._data
        raise httpx.ReadError("connection reset")


def error(status: int, code: str, message: str | None = None, **more: Any) -> httpx.Response:
    request_id = "req_" + "0" * 32
    body = {"error": {"code": code, "message": message or f"{code} happened", "request_id": request_id, **more}}
    return httpx.Response(status, json=body, headers={"x-request-id": request_id})


class FakeApi:
    """Routes are "METHOD /path" with `{name}` for a segment; each answers with a response, a JSON
    body, a function of the request, or a list of those taken one per call (the last repeats)."""

    def __init__(self, routes: dict[str, Answer | list[Answer]] | None = None) -> None:
        self.routes: dict[str, Answer | list[Answer]] = dict(routes or {})
        self.sent: list[httpx.Request] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.sent.append(request)
        for route, answer in self.routes.items():
            method, pattern = route.split(" ", 1)
            regex = "^" + re.sub(r"\\\{[a-z_]+\\\}", "[^/]+", re.escape(pattern)) + "$"
            if request.method == method and re.match(regex, request.url.raw_path.decode().split("?")[0]):
                if isinstance(answer, list):
                    answer = answer.pop(0) if len(answer) > 1 else answer[0]
                if callable(answer):
                    answer = answer(request)
                return answer if isinstance(answer, httpx.Response) else httpx.Response(200, json=answer)
        return error(404, "not_found", f"the fake has no route {request.method} {request.url.path}")

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def bodies(self, method: str, path: str) -> list[Any]:
        return [json.loads(request.content or b"null") for request in self.sent if request.method == method and request.url.path == path]


@dataclass
class Ran:
    code: int
    out: str
    err: str
    raw: bytes

    def json(self) -> Any:
        return json.loads(self.out)

    def error(self) -> dict[str, Any]:
        """The error of a --json run: the last line on stderr (notices come before it)."""
        return json.loads(self.err.splitlines()[-1])["error"]

    def notices(self) -> list[dict[str, Any]]:
        """The notices of a --json run, in order."""
        lines = [json.loads(line) for line in self.err.splitlines() if line.startswith('{"notice"')]
        return [line["notice"] for line in lines]


class Waits:
    """What `se` was told to wait (seconds, in order) and which pages it opened in a browser; it waits
    for nothing and opens nothing."""

    def __init__(self, opens: bool = True) -> None:
        self.slept: list[float] = []
        self.opened: list[str] = []
        self.opens = opens

    async def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)

    def browser(self, url: str) -> bool:
        self.opened.append(url)
        return self.opens


class Programs:
    """The programs `se` ran, in order, and what each printed back: a test gives one answer per
    program it expects se to run, and se running one the test did not expect fails the test."""

    def __init__(self, *answers: subprocess.CompletedProcess[str]) -> None:
        self.ran: list[list[str]] = []
        self._answers = list(answers)

    def __call__(self, command: list[str]) -> subprocess.CompletedProcess[str]:
        self.ran.append(command)
        assert self._answers, f"se ran {command}, which the test gave no answer for"
        return self._answers.pop(0)


def printed(stdout: str = "", *, code: int = 0, stderr: str = "") -> subprocess.CompletedProcess[str]:
    """What a program se ran left behind."""
    return subprocess.CompletedProcess([], code, stdout, stderr)


def se(argv: list[str], *, home: Path, api: FakeApi | None = None, env: dict[str, str] | None = None, cwd: Path | None = None, stdin: str = "",
       waits: Waits | None = None, programs: Programs | None = None, checks: bool = False) -> Ran:
    """Runs `se` with a home of its own, the fake API, and SE_API/SE_KEY set unless `env` says
    otherwise. The once-a-day check for the se the platform runs is left out unless `checks` asks
    for it: a command's own calls, and what it prints, are what a test is about."""
    stdout = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    stderr = io.StringIO()
    environ = {"SE_API": API, "SE_KEY": KEY} if env is None else env
    waits = waits or Waits()
    checking = se_cli.check
    if not checks:
        se_cli.check = lambda context, command: None
    try:
        code = main(argv, environ=environ, home=home, cwd=cwd or home, stdin=io.StringIO(stdin), stdout=stdout, stderr=stderr,
                    transport=(api or FakeApi()).transport(), poll=0.001, retry=QUICK_RETRY, patience=QUICK_PATIENCE, browser=waits.browser, sleep=waits.sleep,
                    runner=programs or Programs())
    finally:
        se_cli.check = checking
    stdout.flush()
    raw = stdout.buffer.getvalue()
    return Ran(code, raw.decode("utf-8", errors="replace"), stderr.getvalue(), raw)


def manifest() -> dict[str, Any]:
    return {"benchmark_version_digest": "d", "split_digest": "s", "grader_spec_digest": None, "judge_model_snapshot": None, "metric_script_sha256": None, "runtime": "default",
            "runtime_image_digest": None, "harness_digest": None, "agent_model_and_sampling": {"agent": "nop", "provider": None, "model": None, "kwargs": {}}, "harbor_version": None}


def eval_run(run_id: str = "evr_1", *, state: str = "running", settled: bool = False, finished: int = 0, total: int = 2, split: str = "train",
             holdout: bool = False, mean: float | None = None, run_type: str = "nop", **more: Any) -> dict[str, Any]:
    rewards = {} if mean is None else {"reward": {"mean": mean, "count": finished}}
    return {"workspace_id": "ws_test", "eval_run_id": run_id, "type": run_type, "state": state, "settled": settled, "benchmark": "bench", "version": 1, "split": split,
            "holdout": holdout, "agent": run_type, "rewards": rewards, "metrics": None, "metric_script_sha256": None, "manifest": manifest(), "session_id": None,
            "trials": {"total": total, "queued": 0, "running": total - finished, "finished": finished, "cancelled": 0}, **more}


def trial(task: str, reward: float | None, *, trial_id: str | None = None, error_type: str | None = None, readable: bool = True) -> dict[str, Any]:
    return {"trial_id": trial_id or f"tr_{task}", "task": task, "trial": f"{task}__abc", "state": "finished",
            "rewards": None if reward is None else {"reward": reward}, "has_valid_reward": reward is not None,
            "error_type": error_type, "artifacts_readable": readable}


def benchmark(name: str = "bench", splits: dict[str, int] | None = None, holdout: list[str] | None = None, runtime: str | None = None) -> dict[str, Any]:
    counts = splits or {"train": 3, "dev": 1, "test": 2}
    return {"workspace_id": "ws_test", "name": name, "owner": "acct_1", "description": "", "version": 1, "version_id": "bnv_" + "1" * 32, "versions": [1],
            "holdout": ["test"] if holdout is None else holdout,
            "runtime": runtime, "updated_at": "2026-11-27T02:36:29Z", "splits": {split: {"count": count} for split, count in counts.items()}}


def acceptance(state: str, candidate: float | None = None, current: float | None = None, **more: Any) -> dict[str, Any]:
    delta = None if candidate is None or current is None else candidate - current
    return {"acceptance_id": "acc_" + "1" * 32, "scenario_id": "sc_1", "benchmark_version_id": "bnv_" + "1" * 32, "split": "test", "mode": "standard", "holdout_verified": state in {"pending", "approved"},
            "candidate": {"model": "ark/a", "snapshot_id": "snap_new", "evaluation_id": "ev_1", "score": candidate},
            "current": {"model": "ark/a", "snapshot_id": "snap_old", "evaluation_id": "ev_2", "score": current},
            "delta": delta, "bundle_sha256": "a" * 64, "state": state, "error": None, "submitted_by": "user_1",
            "submitted_at": "2026-12-05T01:02:03Z", "decided_by": None, "decided_at": None, "note": None, "session_id": None, "harness_save": None, **more}


def account() -> dict[str, Any]:
    return {"account_id": "acct_1", "name": "Acme", "slug": "acme", "type": "team", "training_consent_default": "tenant_only"}


# Each verdict's scores, as a check's runs would give them.
SCORES = {"passed": (0.0, 1.0), "no_solution": (0.0, None), "nop_scored": (1.0, 1.0), "oracle_too_low": (0.0, 0.1), "error": (0.0, None), "not_run": (None, None)}


def check_view(rows: list[tuple[str, str]], *, check_id: str = "chk_1", oracle_run: str | None = "evr_oracle", oracle_min_score: float = 0.2) -> dict[str, Any]:
    """A check whose runs have ended, each task judged by the service (GET /v1/checks/{check_id})."""
    tasks = [{"task_id": task, "nop": SCORES[verdict][0], "oracle": SCORES[verdict][1], "solution": verdict != "no_solution", "verdict": verdict,
              "passed": verdict in ("passed", "no_solution"), "error": {"error": "oracle: VerifierTimeoutError", "not_run": "nop: the run cancelled before this task's trial finished"}.get(verdict)} for task, verdict in rows]
    return {"check_id": check_id, "state": "ended", "oracle_min_score": oracle_min_score, "nop_run_id": "evr_nop", "oracle_run_id": oracle_run,
            "tasks": tasks, "created_at": "2026-12-11T02:36:29Z"}


def version(number: int = 1, **more: Any) -> dict[str, Any]:
    return {"workspace_id": "ws_test", "name": "my-bench", "version": number, "sha256": "f" * 64, "size": 3200, "tasks": 6, "splits": {"train": 3, "dev": 1, "test": 2},
            "holdout": ["test"], "description": "", "runtime": None, "created_at": "2026-11-27T02:36:29Z", "stored": "tos", "split_source": "auto", **more}


def benchmark_dir(root: Path) -> Path:
    for idx, task in enumerate(("task-1", "task-2"), 1):
        (root / task / "tests").mkdir(parents=True)
        (root / task / "task.toml").write_text('version = "1.0"\n\n[metadata]\nreward_type = "binary"\n')
        (root / task / "instruction.md").write_text(f"Solve task {idx}: write result_{idx}.txt\n")
        test_sh = root / task / "tests" / "test.sh"
        test_sh.write_text("#!/usr/bin/env bash\nmkdir -p /logs/verifier\nif [ -f /app/out.txt ]; then echo 1 > /logs/verifier/reward.txt; else echo 0 > /logs/verifier/reward.txt; fi\n")
        test_sh.chmod(0o755)
    return root

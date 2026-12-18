"""A transport the tests answer, recording each request, and helpers for answers."""

from __future__ import annotations

from collections.abc import Callable

import httpx

from superevolve_sdk import Client, Retry

QUICK = Retry(attempts=3, delay=0.001)


class Fake:
    def __init__(self, answer: Callable[[httpx.Request, int], httpx.Response]) -> None:
        self.sent: list[httpx.Request] = []
        self._answer = answer

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.sent.append(request)
        return self._answer(request, len(self.sent) - 1)

    def client(self, **options) -> Client:
        options.setdefault("base_url", "https://api.test")
        options.setdefault("retry", QUICK)
        return Client(transport=httpx.MockTransport(self.handle), **options)


def error(status: int, code: str, request_id: str = "req_1") -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code, "message": f"{code} happened", "request_id": request_id}}, headers={"x-request-id": request_id})


class CutStream(httpx.AsyncByteStream):
    """A body that gives these chunks, then is cut as a dropped connection is."""

    def __init__(self, chunks: list[str]) -> None:
        self._chunks = chunks

    async def __aiter__(self):
        for chunk in self._chunks:
            yield chunk.encode()
        raise httpx.ReadError("connection reset")


def events(chunks: list[str], cut: bool = False) -> httpx.Response:
    headers = {"content-type": "text/event-stream"}
    if cut:
        return httpx.Response(200, headers=headers, stream=CutStream(chunks))
    return httpx.Response(200, headers=headers, content="".join(chunks).encode())


def message(id_: int, type_: str, **data) -> str:
    import json

    return f"id: {id_}\nevent: {type_}\ndata: {json.dumps({'type': type_, **data})}\n\n"


def acceptance(state: str, score: float | None = None) -> dict:
    version = {"model": "ark/a", "snapshot_id": "snap", "evaluation_id": "ev", "score": score}
    return {
        "acceptance_id": "acc_" + "0" * 32, "scenario_id": "sc_1", "benchmark_version_id": "bnv_" + "0" * 32, "split": "test", "mode": "standard", "holdout_verified": state in {"approved", "pending"},
        "candidate": version, "current": version,
        "delta": None, "bundle_sha256": "a" * 64, "state": state, "error": None, "submitted_by": "u1",
        "submitted_at": "2026-12-05T00:00:00Z", "decided_by": None, "decided_at": None, "note": None, "session_id": None, "harness_save": None,
    }


def eval_run(settled: bool, finished: int) -> dict:
    return {"workspace_id": "ws_home", "eval_run_id": "evr_1", "type": "nop", "state": "finished" if settled else "running", "trials": {"total": 2, "queued": 0, "running": 2 - finished, "finished": finished, "cancelled": 0},
            "rewards": {}, "metrics": None, "metric_script_sha256": None, "benchmark": "b", "version": 1, "split": "train", "holdout": False, "agent": "nop", "settled": settled, "session_id": None,
            "manifest": {"benchmark_version_digest": "d", "split_digest": "s", "grader_spec_digest": None, "judge_model_snapshot": None, "metric_script_sha256": None, "runtime": "default",
                         "runtime_image_digest": None, "harness_digest": None, "agent_model_and_sampling": {"agent": "nop", "provider": None, "model": None, "kwargs": {}}, "harbor_version": None}}

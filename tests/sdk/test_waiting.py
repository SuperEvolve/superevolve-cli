import asyncio
import time

import httpx
import pytest

from fakes import Fake, acceptance, error, eval_run
from superevolve_sdk import ApiConnectionError, ApiError, Patience, upload_dataset, wait_for_acceptance, wait_for_eval_run

QUICK_PATIENCE = Patience(seconds=0.5, delay=0.001, max_delay=0.005)


def dropped(request):
    raise httpx.ConnectError("connection reset")


def answering(*answers):
    """A fake that gives these answers in turn, one per try (a function raises or answers)."""
    return Fake(lambda request, index: answers[index](request) if callable(answers[index]) else answers[index])


def test_a_wait_reads_through_dropped_connections_and_gateway_errors_until_the_run_settles():
    # Every try counts: the client tries a dropped connection, a 502 page and a retryable code three
    # times before the wait sees the failure; a 500 page it does not try again itself.
    fake = answering(*[dropped] * 3, *[httpx.Response(502, text="<html>bad gateway</html>")] * 3, httpx.Response(500, text="proxy error"),
                     *[error(503, "database_unavailable")] * 3, httpx.Response(200, json=eval_run(True, 2)))
    seen = []
    done = asyncio.run(wait_for_eval_run(fake.client(), "evr_1", interval=0.001, patience=QUICK_PATIENCE, on_reading=lambda read: seen.append(read.trials.finished)))
    assert (done.settled, seen, len(fake.sent), {request.method for request in fake.sent}) == (True, [2], 11, {"GET"})


def test_a_wait_gives_up_after_its_patience_with_the_last_failure():
    fake = Fake(lambda request, _: dropped(request))
    patience = Patience(seconds=0.05, delay=0.001, max_delay=0.01)
    with pytest.raises(ApiConnectionError) as raised:
        asyncio.run(wait_for_acceptance(fake.client(), "acc_1", interval=0.001, patience=patience))
    assert isinstance(raised.value.__cause__, httpx.ConnectError)
    assert len(fake.sent) > 3 and "0 s at most" in raised.value.__notes__[0]


def test_a_refusal_or_a_failure_the_contract_says_will_not_pass_ends_the_wait_at_once():
    for code, status in (("run_not_found", 404), ("engine_unconfigured", 503), ("internal_error", 500)):
        fake = answering(error(status, code))
        with pytest.raises(ApiError) as raised:
            asyncio.run(wait_for_eval_run(fake.client(), "evr_1", interval=0.001, patience=QUICK_PATIENCE))
        assert (raised.value.code, len(fake.sent)) == (code, 1)


def test_a_reading_that_comes_back_starts_the_patience_over():
    # Two outages, each shorter than the patience, together longer: a reading between them resets it.
    def slow_drop(request):
        time.sleep(0.05)
        dropped(request)

    fake = answering(*[slow_drop] * 6, httpx.Response(200, json=acceptance("evaluating")), *[slow_drop] * 6, httpx.Response(200, json=acceptance("pending", 0.5)))
    patience = Patience(seconds=0.25, delay=0.001, max_delay=0.001)
    seen = []
    done = asyncio.run(wait_for_acceptance(fake.client(), "acc_1", interval=0.001, patience=patience, on_reading=lambda read: seen.append(read.state)))
    assert (done.state, seen) == ("pending", ["evaluating", "pending"])


def test_an_upload_being_checked_is_waited_for_through_a_dropped_connection(tmp_path):
    package = tmp_path / "bench.tar.gz"
    package.write_bytes(b"package")
    upload = {"upload_id": "up_1", "name": "bench", "state": "processing"}
    fake = answering(httpx.Response(200, json=upload), *[dropped] * 3, httpx.Response(200, json={**upload, "state": "failed", "error_code": "tasks_invalid", "error": "bad"}))
    done = asyncio.run(upload_dataset(fake.client(), package, name="bench", sha256="a" * 64, poll_interval=0.001, patience=QUICK_PATIENCE))
    assert (done.state, [request.method for request in fake.sent]) == ("failed", ["POST", "GET", "GET", "GET", "GET"])

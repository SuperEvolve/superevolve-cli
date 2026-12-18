import asyncio
import hashlib

import httpx
import pytest

from fakes import CutStream, Fake, acceptance, error, eval_run
from superevolve_sdk import ApiConnectionError, IntegrityError, download_accepted_bundle, wait_for_acceptance, wait_for_eval_run


def test_an_acceptance_is_read_until_it_is_no_longer_evaluating():
    states = ["evaluating", "evaluating", "pending"]
    fake = Fake(lambda request, index: httpx.Response(200, json=acceptance(states[index], 0.5)))
    seen = []
    done = asyncio.run(wait_for_acceptance(fake.client(), "acc_1", interval=0.001, on_reading=lambda read: seen.append(read.state)))
    assert (done.state, seen, fake.sent[0].url.path) == ("pending", ["evaluating", "evaluating", "pending"], "/molt/v1/acceptances/acc_1")


def test_each_reading_of_an_eval_run_is_reported_until_it_settles():
    readings = [eval_run(False, 0), eval_run(False, 1), eval_run(True, 2)]
    fake = Fake(lambda request, index: httpx.Response(200, json=readings[index]))
    seen = []
    done = asyncio.run(wait_for_eval_run(fake.client(), "evr_1", interval=0.001, on_reading=lambda read: seen.append(read.trials.finished)))
    assert (done.settled, seen) == (True, [0, 1, 2])


def test_a_bundle_is_written_once_its_digest_matches_the_header(tmp_path):
    body = b"bundle bytes" * 1000
    digest = hashlib.sha256(body).hexdigest()
    fake = Fake(lambda request, _: httpx.Response(200, content=body, headers={"x-bundle-sha256": digest.upper()}))
    out = tmp_path / "bundle.tar.gz"
    assert asyncio.run(download_accepted_bundle(fake.client(), "acc_1", out)) == digest
    assert (out.read_bytes(), fake.sent[0].url.path, sorted(path.name for path in tmp_path.iterdir())) == (body, "/molt/v1/acceptances/acc_1/bundle", ["bundle.tar.gz"])


def test_a_bundle_under_another_digest_or_none_leaves_no_file(tmp_path):
    out = tmp_path / "bundle.tar.gz"
    wrong = Fake(lambda request, _: httpx.Response(200, content=b"tampered", headers={"x-bundle-sha256": "b" * 64}))
    with pytest.raises(IntegrityError, match="b{64}") as raised:
        asyncio.run(download_accepted_bundle(wrong.client(), "acc_1", out))
    assert (raised.value.expected, raised.value.actual) == ("b" * 64, hashlib.sha256(b"tampered").hexdigest())
    unsigned = Fake(lambda request, _: httpx.Response(200, content=b"bytes"))
    with pytest.raises(IntegrityError, match="X-Bundle-SHA256"):
        asyncio.run(download_accepted_bundle(unsigned.client(), "acc_1", out))
    assert list(tmp_path.iterdir()) == []


def test_a_refused_download_is_the_service_error_and_writes_nothing(tmp_path):
    fake = Fake(lambda request, _: error(409, "acceptance_not_approved"))
    with pytest.raises(Exception) as raised:
        asyncio.run(download_accepted_bundle(fake.client(), "acc_1", tmp_path / "b.tar.gz"))
    assert getattr(raised.value, "code", None) == "acceptance_not_approved"
    assert list(tmp_path.iterdir()) == []


def test_a_bundle_cut_off_midway_is_a_connection_error_and_leaves_no_file(tmp_path):
    cut = Fake(lambda request, _: httpx.Response(200, headers={"x-bundle-sha256": "a" * 64}, stream=CutStream(["part of it"])))
    with pytest.raises(ApiConnectionError, match="cut off") as raised:
        asyncio.run(download_accepted_bundle(cut.client(), "acc_1", tmp_path / "b.tar.gz"))
    assert isinstance(raised.value.__cause__, httpx.ReadError)
    assert list(tmp_path.iterdir()) == []


def test_a_bundle_that_cannot_take_its_name_leaves_no_partial_file(tmp_path):
    body = b"bytes"
    fake = Fake(lambda request, _: httpx.Response(200, content=body, headers={"x-bundle-sha256": hashlib.sha256(body).hexdigest()}))
    taken = tmp_path / "taken"
    (taken / "inside").mkdir(parents=True)
    with pytest.raises(OSError):
        asyncio.run(download_accepted_bundle(fake.client(), "acc_1", taken))
    assert sorted(path.name for path in tmp_path.iterdir()) == ["taken"]

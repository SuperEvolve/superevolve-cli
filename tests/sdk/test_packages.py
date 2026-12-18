import asyncio
import hashlib

import httpx
import pytest

from fakes import CutStream, Fake, error
from superevolve_sdk import ApiConnectionError, ApiError, IntegrityError, agent_packages_pointer, download_agent_packages, models

BODY = b"agent-packages" * 500
DIGEST = hashlib.sha256(BODY).hexdigest()


def pointer(sha256=DIGEST):
    return {"package": "agent-packages", "channel": "prod", "sha256": sha256, "size_bytes": len(BODY), "source_commit": "1" * 40,
            "published_at": "2026-12-06T08:00:00Z"}


def test_a_channel_answers_the_version_it_points_at():
    fake = Fake(lambda request, _: httpx.Response(200, json=pointer()))
    read = asyncio.run(agent_packages_pointer(fake.client(), "beta"))
    assert (read.sha256, read.size_bytes, fake.sent[0].url.path) == (DIGEST, len(BODY), "/v1/packages/agent-packages/beta")
    missing = Fake(lambda request, _: error(404, "channel_not_found"))
    with pytest.raises(ApiError) as raised:
        asyncio.run(agent_packages_pointer(missing.client(), "canary"))
    assert raised.value.code == "channel_not_found"


def test_a_version_is_kept_only_when_its_bytes_have_the_pointers_digest(tmp_path):
    out = tmp_path / "bundle.tar.gz"
    good = Fake(lambda request, _: httpx.Response(200, content=BODY, headers={"x-bundle-sha256": DIGEST}))
    asyncio.run(download_agent_packages(good.client(), models.PackagePointer.from_dict(pointer()), out))
    assert (out.read_bytes(), good.sent[0].url.path) == (BODY, f"/v1/packages/agent-packages/bundles/{DIGEST}")
    out.unlink()
    # The answer claims the pointer's digest, but its bytes are others: the pointer decides.
    swapped = Fake(lambda request, _: httpx.Response(200, content=b"other bytes", headers={"x-bundle-sha256": DIGEST}))
    with pytest.raises(IntegrityError) as raised:
        asyncio.run(download_agent_packages(swapped.client(), models.PackagePointer.from_dict(pointer()), out))
    assert (raised.value.expected, raised.value.actual) == (DIGEST, hashlib.sha256(b"other bytes").hexdigest())
    # An answer for another digest, or for none, is not read at all.
    for headers in ({"x-bundle-sha256": "b" * 64}, {}):
        other = Fake(lambda request, _, headers=headers: httpx.Response(200, content=BODY, headers=headers))
        with pytest.raises(IntegrityError, match="X-Bundle-SHA256"):
            asyncio.run(download_agent_packages(other.client(), models.PackagePointer.from_dict(pointer()), out))
    assert list(tmp_path.iterdir()) == []


def test_a_version_cut_off_midway_is_a_connection_error_and_leaves_no_file(tmp_path):
    cut = Fake(lambda request, _: httpx.Response(200, headers={"x-bundle-sha256": DIGEST}, stream=CutStream(["part of it"])))
    with pytest.raises(ApiConnectionError, match="cut off"):
        asyncio.run(download_agent_packages(cut.client(), models.PackagePointer.from_dict(pointer()), tmp_path / "b.tar.gz"))
    assert list(tmp_path.iterdir()) == []

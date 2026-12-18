import asyncio
import hashlib
import json
import tarfile

import httpx

from fakes import Fake
from superevolve_sdk import pack_directory, sha256_of, upload_harness_candidate, upload_dataset


def test_a_package_is_hashed_a_slice_at_a_time(tmp_path):
    package = tmp_path / "p.tar.gz"
    package.write_bytes(bytes(range(256)) * (9 * 4096 + 1))
    seen = []
    assert sha256_of(package, lambda done, total: seen.append(done)) == hashlib.sha256(package.read_bytes()).hexdigest()
    assert seen == [8 * 1024 * 1024, package.stat().st_size]


def test_a_dataset_upload_sends_only_the_missing_parts_completes_and_waits(tmp_path):
    package = tmp_path / "p.tar.gz"
    package.write_bytes(b"aaaabbbbcc")
    polls = []

    def answer(request, _):
        if request.url.path == "/v1/datasets/uploads":
            return httpx.Response(200, json={"upload_id": "up_1", "state": "uploading", "parts": 3, "part_size": 4, "received": [2]})
        if request.method == "PUT":
            return httpx.Response(200, json={"part": 1, "size": len(request.content)})
        if request.url.path.endswith("/complete"):
            return httpx.Response(200, json={"upload_id": "up_1", "state": "processing"})
        polls.append(1)
        return httpx.Response(200, json={"upload_id": "up_1", "state": "processing"} if len(polls) < 2 else {"upload_id": "up_1", "state": "ready"})

    fake = Fake(answer)
    progress = []
    done = asyncio.run(upload_dataset(fake.client(), package, name="sql", sha256="f" * 64, on_progress=progress.append, poll_interval=0.001))
    assert done.state == "ready"
    assert json.loads(fake.sent[0].content) == {"name": "sql", "sha256": "f" * 64, "size": 10}
    parts = [request for request in fake.sent if request.method == "PUT"]
    assert [(request.url.path, request.content) for request in parts] == [
        ("/v1/datasets/uploads/up_1/parts/1", b"aaaa"), ("/v1/datasets/uploads/up_1/parts/3", b"cc"),
    ]
    assert [(step.phase, step.done) for step in progress] == [("sending", 1), ("sending", 2), ("sending", 2), ("checking", 0), ("checking", 0)]


def test_a_bundle_streams_as_gzip(tmp_path):
    bundle = tmp_path / "b.tar.gz"
    bundle.write_bytes(b"gz")
    bundled = {"candidate_id": "b" * 16, "sha256": "a" * 64, "file_count": 1, "top_level": ["agent"], "mounted_at": "/opt/bundle", "detected_agent": "dsh"}
    fake = Fake(lambda request, _: httpx.Response(200, json=bundled))
    asyncio.run(upload_harness_candidate(fake.client(), bundle))
    assert (fake.sent[0].url.path, fake.sent[0].headers["content-type"], fake.sent[0].read()) == ("/v1/harnesses/candidates", "application/gzip", b"gz")


def test_a_directory_is_packed_with_executable_bits_and_a_link_is_refused(tmp_path):
    root = tmp_path / "pack"
    (root / "task-1" / "tests").mkdir(parents=True)
    (root / "task-1" / "task.toml").write_text('name = "t"\n')
    (root / "task-1" / "tests" / "test.sh").write_text("#!/bin/sh\n")
    (root / "task-1" / "tests" / "test.sh").chmod(0o755)
    archive = pack_directory(root, tmp_path / "out.tar.gz")
    with tarfile.open(archive) as opened:
        assert [(member.name, member.type, member.mode) for member in opened.getmembers()] == [
            ("task-1", tarfile.DIRTYPE, 0o755), ("task-1/task.toml", tarfile.REGTYPE, 0o644),
            ("task-1/tests", tarfile.DIRTYPE, 0o755), ("task-1/tests/test.sh", tarfile.REGTYPE, 0o755),
        ]
    (root / "hosts").symlink_to("/etc/hosts")
    try:
        pack_directory(root, tmp_path / "again.tar.gz")
        raise AssertionError("a link was packed")
    except ValueError as refused:
        assert "neither a file nor a directory" in str(refused)
    assert not (tmp_path / "again.tar.gz").exists()


def test_a_refused_directory_leaves_no_temporary_directory(tmp_path, monkeypatch):
    made = []
    real = __import__("tempfile").mkdtemp
    monkeypatch.setattr("superevolve_sdk.pack.tempfile.mkdtemp", lambda **options: made.append(real(dir=tmp_path, **options)) or made[-1])
    root = tmp_path / "pack"
    root.mkdir()
    (root / "link").symlink_to("/etc/hosts")
    try:
        pack_directory(root)
        raise AssertionError("a link was packed")
    except ValueError:
        pass
    assert made == []
    (root / "link").unlink()
    (root / "file").write_text("x")
    packed = pack_directory(root)
    assert made == [str(packed.parent)]

import io
import json
import tarfile
from pathlib import Path

import httpx

from se_fake import CutBody, FakeApi, check_view, eval_run, se, version

BASE = ".superevolve/dataset.json"


def archive(files: dict[str, str], *, link: tuple[str, str] | None = None) -> bytes:
    """A pulled version as the service packs it: regular files (and a link, for the refusal)."""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as packed:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            packed.addfile(info, io.BytesIO(data))
        if link is not None:
            info = tarfile.TarInfo(link[0])
            info.type = tarfile.SYMTYPE
            info.linkname = link[1]
            packed.addfile(info)
    return out.getvalue()


def pulled(version_number: int = 3) -> dict[str, str]:
    return {
        "splits.json": json.dumps({"description": "", "runtime": None, "holdout": ["test"], "splits": {"train": ["task-1"], "test": ["task-2"]}}),
        BASE: json.dumps({"workspace_id": "ws_test", "name": "my-bench", "version": version_number}),
        "task-1/task.toml": 'version = "1.0"\n',
        "task-1/instruction.md": "do it\n",
        "task-2/task.toml": 'version = "1.0"\n',
        "task-2/instruction.md": "do that\n",
    }


def download(body: bytes | httpx.AsyncByteStream, version_number: str | None = "3") -> httpx.Response:
    headers = {"content-type": "application/gzip", **({} if version_number is None else {"x-dataset-version": version_number})}
    return httpx.Response(200, headers=headers, stream=body) if isinstance(body, httpx.AsyncByteStream) else httpx.Response(200, headers=headers, content=body)


def hosted(answer: httpx.Response) -> dict:
    """The download of my-bench, and the versions the service lists for it."""
    return {
        "GET /v1/datasets/my-bench": {"name": "my-bench", "versions": [version(3, version_tag="0.3.0")]},
        "GET /v1/datasets/my-bench/download": answer,
    }


def uploads(ready: dict) -> dict:
    return {
        "POST /v1/datasets/uploads": {"upload_id": "up_1", "state": "uploading", "parts": 1, "part_size": 8 << 20, "received": []},
        "PUT /v1/datasets/uploads/up_1/parts/1": {"part": 1, "size": 1},
        "POST /v1/datasets/uploads/up_1/complete": {"upload_id": "up_1", "state": "processing"},
        "GET /v1/datasets/uploads/up_1": ready,
    }


def test_pull_downloads_the_requested_tag_without_git_history(tmp_path):
    api = FakeApi(hosted(download(archive(pulled()))))
    ran = se(["benchmark", "pull", "my-bench", "--version", "v0.3", "--json"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    assert api.sent[-1].url.params["version"] == "v0.3"
    assert [request.url.path for request in api.sent] == ["/v1/datasets/my-bench", "/v1/datasets/my-bench/download"]
    assert not (tmp_path / "my-bench" / ".git").exists()
    bad = FakeApi(hosted(download(archive({**pulled(), "task-1/.git/config": "unexpected"}))))
    refused = se(["benchmark", "pull", "my-bench", "-o", "second", "--json"], home=tmp_path, api=bad)
    assert refused.error()["code"] == "dataset_archive_invalid"
    assert not (tmp_path / "second").exists()


def test_pull_names_the_version_as_its_publisher_wrote_it(tmp_path):
    ran = se(["benchmark", "pull", "my-bench"], home=tmp_path, api=FakeApi(hosted(download(archive(pulled())))))
    assert ran.code == 0, ran.err
    assert "Pulled my-bench 0.3.0: 2 tasks" in ran.out and "only while version 0.3.0 is still the latest" in ran.out


def test_pull_puts_a_version_into_a_new_directory_and_a_push_of_it_goes_on_from_there(tmp_path):
    api = FakeApi(hosted(download(archive(pulled()))))
    ran = se(["benchmark", "pull", "my-bench", "--version", "3", "-o", "work/bench", "--json"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    directory = tmp_path / "work" / "bench"
    assert ran.json() == {"workspace_id": "ws_test", "name": "my-bench", "version": 3, "directory": str(directory), "splits": {"train": 1, "test": 1}}
    assert api.sent[-1].url.params["version"] == "3"
    assert (directory / "task-1" / "instruction.md").read_text() == "do it\n"
    assert json.loads((directory / BASE).read_text()) == {"workspace_id": "ws_test", "name": "my-bench", "version": 3}
    # Nothing but the version is left beside it.
    assert sorted(path.name for path in (tmp_path / "work").iterdir()) == ["bench"]

    (directory / "task-1" / "instruction.md").write_text("do it better\n")
    api = FakeApi(uploads({"upload_id": "up_1", "state": "ready", "result": version(4)}))
    ran = se(["benchmark", "push", str(directory), "--version", "0.4.0", "--json"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    # The dataset and workspace it came from, and the version it was pulled from inside the package
    # for the service to check.
    assert api.bodies("POST", "/v1/datasets/uploads")[0]["name"] == "my-bench"
    assert {request.headers["x-workspace-id"] for request in api.sent} == {"ws_test"}
    part = next(request for request in api.sent if request.method == "PUT")
    with tarfile.open(fileobj=io.BytesIO(part.content)) as package:
        assert json.loads(package.extractfile(BASE).read())["version"] == 3
    # The next push goes on from the version this one registered.
    assert json.loads((directory / BASE).read_text()) == {"workspace_id": "ws_test", "name": "my-bench", "version": 4}


def test_a_pulled_directory_is_pushed_to_its_dataset_only_and_a_stale_one_says_what_to_do(tmp_path):
    api = FakeApi(hosted(download(archive(pulled()))))
    assert se(["benchmark", "pull", "my-bench"], home=tmp_path, api=api).code == 0
    directory = tmp_path / "my-bench"
    # The service checks the base it carries: pushed under another name, or to another workspace,
    # it registers nothing and says why.
    renamed = {"upload_id": "up_1", "state": "failed", "error_code": "invalid_benchmark",
               "error": "this directory was pulled from dataset my-bench; push it as my-bench"}
    ran = se(["benchmark", "push", str(directory), "--name", "other-bench", "--version", "0.4.0"], home=tmp_path, api=FakeApi(uploads(renamed)))
    assert (ran.code, "push it as my-bench" in ran.out) == (1, True)
    moved = {"upload_id": "up_1", "state": "failed", "error_code": "workspace_mismatch", "error": "this directory was pulled from workspace ws_test"}
    other = FakeApi(uploads(moved))
    ran = se(["benchmark", "push", str(directory), "--workspace", "ws_other", "--version", "0.4.0"], home=tmp_path, api=other)
    assert ran.code == 1
    assert {request.headers["x-workspace-id"] for request in other.sent} == {"ws_other"}
    assert "--workspace" in ran.out
    elsewhere = FakeApi()
    # Its splits.json holds the description, runtime and splits: the flags would be ignored, so they are refused.
    ran = se(["benchmark", "push", str(directory), "--version", "0.4.0", "--description", "new words", "--auto-split", "train=0.5,test=0.5", "--json"], home=tmp_path, api=elsewhere)
    assert (ran.code, ran.error()["code"], elsewhere.sent) == (2, "invalid_input", [])
    assert "--description, --auto-split have no effect" in ran.error()["message"]
    conflict = {"upload_id": "up_1", "state": "failed", "error_code": "dataset_conflict",
                "error": "version 4 of my-bench was registered after version 3, which this directory was pulled from"}
    ran = se(["benchmark", "push", str(directory), "--version", "0.4.0"], home=tmp_path, api=FakeApi(uploads(conflict)))
    assert ran.code == 1
    assert "version 4 of my-bench" in ran.out
    assert "se benchmark pull my-bench -o <new directory>" in ran.out
    # Nothing was registered, so the base stays as pulled.
    assert json.loads((directory / BASE).read_text())["version"] == 3


def test_pull_takes_no_directory_with_something_in_it_and_leaves_nothing_when_the_version_does_not_arrive_whole(tmp_path):
    taken = tmp_path / "my-bench"
    taken.mkdir()
    (taken / "notes.md").write_text("mine\n")
    api = FakeApi()
    ran = se(["benchmark", "pull", "my-bench", "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.error()["code"], api.sent) == (4, "directory_not_empty", [])
    empty = tmp_path / "empty"
    empty.mkdir()
    whole = archive(pulled())
    for answer, code, exit_code in (
        (download(CutBody(whole[: len(whole) // 2])), "connection_failed", 5),
        (download(archive(pulled(), link=("task-1/peek", "/etc/hosts"))), "dataset_archive_invalid", 6),
        (download(b"not a tar.gz"), "dataset_archive_invalid", 6),
        (download(whole, version_number=None), "digest_mismatch", 6),
    ):
        ran = se(["benchmark", "pull", "my-bench", "-o", "empty", "--json"], home=tmp_path, api=FakeApi(hosted(answer)))
        assert (ran.code, ran.error()["code"]) == (exit_code, code), ran.err
        assert sorted(path.name for path in tmp_path.iterdir() if path.name not in {".config", ".cache"}) == ["empty", "my-bench"], code
        assert list(empty.iterdir()) == [], code
    missing = se(["benchmark", "pull", "gone", "--json"], home=tmp_path, api=FakeApi())
    assert (missing.code, missing.error()["code"]) == (4, "not_found")
    assert not (tmp_path / "gone").exists()


def test_a_directory_that_was_not_pulled_is_uploaded_whole_and_gets_no_base(tmp_path):
    directory = Path(tmp_path / "fresh")
    for task in ("task-1", "task-2"):
        (directory / task).mkdir(parents=True)
        (directory / task / "task.toml").write_text('version = "1.0"\n')
    ran = se(["benchmark", "push", str(directory), "--version", "0.1.0", "--auto-split", "train=0.5,test=0.5", "--json"], home=tmp_path,
             api=FakeApi(uploads({"upload_id": "up_1", "state": "ready", "result": version(1, name="fresh")})))
    assert ran.code == 0, ran.err
    assert not (directory / BASE).exists()


def test_a_push_of_changed_tasks_not_checked_checks_them_then_pushes_again(tmp_path):
    directory = tmp_path / "bench"
    for path, content in {**pulled(), "task-1/instruction.md": "do it better\n"}.items():
        (directory / path).parent.mkdir(parents=True, exist_ok=True)
        (directory / path).write_text(content)
    required = {"upload_id": "up_1", "state": "failed", "error_code": "check_required", "error": "1 changed tasks have no finished check",
                "invalid_tasks": [{"task_id": "task-1", "error": "changed and not checked"}]}
    started = {"check_id": "chk_1", "tasks": ["task-1"], "without_solution": [], "nop": eval_run("evr_nop", state="queued"), "oracle": eval_run("evr_oracle", state="queued")}

    def service(verdict: str, asked: dict = required) -> FakeApi:
        return FakeApi({
            **uploads({}), "GET /v1/datasets/uploads/up_1": [asked, {"upload_id": "up_1", "state": "ready", "result": version(4)}],
            "POST /v1/checks": httpx.Response(202, json=started),
            "GET /v1/eval-runs/evr_nop": eval_run("evr_nop", state="finished", settled=True, finished=1),
            "GET /v1/eval-runs/evr_oracle": eval_run("evr_oracle", state="finished", settled=True, finished=1),
            "GET /v1/checks/chk_1": check_view([("task-1", verdict)]),
        })

    api = service("passed")
    ran = se(["benchmark", "push", str(directory), "--version", "0.4.0", "--json"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    # Only the tasks the service named are checked, on the runtime the directory's splits.json names.
    check = next(request for request in api.sent if request.url.path == "/v1/checks")
    with tarfile.open(fileobj=io.BytesIO(check.content)) as package:
        assert sorted(package.getnames()) == ["splits.json", "task-1", "task-1/instruction.md", "task-1/task.toml"]
    assert len(api.bodies("POST", "/v1/datasets/uploads")) == 2
    assert json.loads((directory / BASE).read_text()) == {"workspace_id": "ws_test", "name": "my-bench", "version": 4}

    # A task that fails its check is shown with why, and the directory is not pushed again.
    (directory / BASE).write_text(json.dumps({"workspace_id": "ws_test", "name": "my-bench", "version": 3}))
    api = service("nop_scored")
    ran = se(["benchmark", "push", str(directory), "--version", "0.4.0", "--json"], home=tmp_path, api=api)
    assert (ran.code, ran.json()["checks"][0]["passed"], len(api.bodies("POST", "/v1/datasets/uploads"))) == (1, False, 1)
    human = se(["benchmark", "push", str(directory), "--version", "0.4.0"], home=tmp_path, api=service("nop_scored"))
    assert "1 changed task did not pass its check" in human.out and "doing nothing scores, so the tests are too loose" in human.out
    assert json.loads((directory / BASE).read_text())["version"] == 3

    # Run again after it gave up waiting: the check still running is waited for, not started again.
    running = {**required, "invalid_tasks": [{"task_id": "task-1", "error": "its check chk_1 is still running", "check_id": "chk_1"}]}
    api = service("passed", running)
    ran = se(["benchmark", "push", str(directory), "--version", "0.4.0", "--json"], home=tmp_path, api=api)
    assert (ran.code, [request.url.path for request in api.sent if request.method == "POST" and "checks" in request.url.path]) == (0, []), ran.err
    assert json.loads((directory / BASE).read_text())["version"] == 4

    # A task id that is no task directory here is not taken as a path.
    (directory / BASE).write_text(json.dumps({"workspace_id": "ws_test", "name": "my-bench", "version": 3}))
    api = service("passed", {**required, "invalid_tasks": [{"task_id": "../elsewhere", "error": "changed and not checked"}]})
    ran = se(["benchmark", "push", str(directory), "--version", "0.4.0", "--json"], home=tmp_path, api=api)
    assert (ran.error()["code"], [request for request in api.sent if request.url.path == "/v1/checks"]) == ("invalid_answer", [])

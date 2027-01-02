"""One benchmark, changed a question at a time or with a directory: what is sent, what comes back, and when nothing is."""
import json

import httpx
from se_fake import FakeApi, error, se

HAS = {"benchmark_id": "bmk_1", "name": "orders", "revision": 6, "count": 2, "questions": [
    {"question_id": "qst_1", "name": "late", "revision": 3, "title": "Late order", "category": None, "split": "train", "instruction": "Answer.", "criteria": [], "baseline": None, "files": [], "lacks": ["criteria"]},
    {"question_id": "qst_2", "name": "lost", "revision": 1, "title": None, "category": None, "split": "train", "instruction": "Find it.", "criteria": [{"criterion_id": "c", "text": "says where", "graded_by": "model"}], "baseline": {"text": "Here"}, "files": [], "lacks": []}]}
NONE = {"added": [], "changed": [], "unchanged": [], "removed": [], "conflicts": []}
ROUTE = "/v1/benchmarks/orders/questions"


def answer(**groups):
    return {"benchmark_id": "bmk_1", "name": "orders", "revision": 7, "count": 3, **NONE, **{key: [{"question_id": "q", "name": name, "revision": 1, **({"current": 5} if key == "conflicts" else {})} for name in names] for key, names in groups.items()}}


def test_questions_are_added_together_and_their_files_go_first(tmp_path):
    (tmp_path / "data.csv").write_text("a,b\n")
    (tmp_path / "new.json").write_text(json.dumps([{"name": "refused", "instruction": "Say no.", "criteria": ["is polite"], "answer": "No.", "materials": {"data.csv": "data.csv"}}, {"instruction": "Say yes."}]))
    api = FakeApi({f"POST {ROUTE}": answer(added=["refused", "q4"])})
    sent, handle = [], api.handle

    def served(request):
        if "/files/" in request.url.path:
            sent.append((request.method, request.url.path))
            return httpx.Response(200, json={"missing": [{"sha256": one, "received": 0} for one in json.loads(request.content)["files"]]} if request.method == "POST" else {"stored": True, "received": 4})
        return handle(request)
    api.handle = served
    import superevolve.commands.questions as questions
    real = questions.send_these
    questions.send_these = lambda files, name, place, _client: real(files, name, {"eval": "https://api.test", "authorization": "", **place}, httpx.Client(transport=httpx.MockTransport(served)))
    try:
        ran = se(["benchmark", "question", "add", "orders", "--from", str(tmp_path / "new.json"), "--create"], home=tmp_path, api=api)
    finally:
        questions.send_these = real
    assert ran.code == 0, ran.err
    body, = api.bodies("POST", ROUTE)
    first, second = body["changes"]
    sha = first["materials"][0]["sha256"]
    assert body["create"] is True and second == {"op": "add", "instruction": "Say yes."}
    assert first == {"op": "add", "name": "refused", "instruction": "Say no.", "criteria": ["is polite"], "baseline": {"text": "No."}, "materials": [{"path": "environment/data.csv", "sha256": sha, "size": 4}]}
    assert [path.split("/files/")[1] for _method, path in sent] == ["missing", sha]
    assert "revision 7" in ran.out and "Sent 2: 2 added, 0 changed" in ran.out and "3 questions now" in ran.out


def test_a_change_names_the_revision_it_was_made_from_and_a_conflict_is_not_a_success(tmp_path):
    api = FakeApi({f"GET {ROUTE}": HAS, f"POST {ROUTE}": [answer(changed=["late"]), answer(conflicts=["late"]), answer(removed=["lost"])]})
    edit = ["benchmark", "question", "edit", "orders", "late", "--criterion", "says when", "--criterion", "says sorry"]
    assert se(edit, home=tmp_path, api=api).code == 0
    ran = se([*edit, "--revision", "2"], home=tmp_path, api=api)
    assert ran.code == 4 and "changed by somebody else since (now revision 5)" in ran.out
    assert se(["benchmark", "question", "rm", "orders", "lost"], home=tmp_path, api=api).code == 0
    assert [body["changes"] for body in api.bodies("POST", ROUTE)] == [
        [{"op": "edit", "revision": 3, "question": "late", "criteria": ["says when", "says sorry"]}],
        [{"op": "edit", "question": "late", "revision": 2, "criteria": ["says when", "says sorry"]}],
        [{"op": "remove", "revision": 1, "question": "lost"}]]


def test_nothing_is_sent_for_a_change_that_says_nothing_or_names_no_question(tmp_path):
    api = FakeApi({f"GET {ROUTE}": HAS})
    for args, code in ((["edit", "orders", "late"], 2), (["edit", "orders", "--title", "x"], 2), (["edit", "orders", "gone", "--title", "x"], 2), (["add", "orders", "--title", "x"], 2)):
        assert se(["benchmark", "question", *args], home=tmp_path, api=api).code == code
    assert not api.bodies("POST", ROUTE)


def test_a_version_is_made_once_and_says_what_is_not_in_it(tmp_path):
    version = {"version": 2, "version_tag": None, "tasks": 11, "made": True, "left_out": [{"question": "late", "reason": "no_criteria"}]}
    api = FakeApi({"POST /v1/benchmarks/orders/versions": [version, {**version, "made": False, "left_out": [], "graded_as_before": ["sum"]}]})
    first, again = (se(["benchmark", "publish", "orders"], home=tmp_path, api=api) for _ in range(2))
    assert "Version v2 of orders, 11 questions" in first.out and "late: no criteria" in first.out
    assert "Nothing changed since version v2" in again.out
    assert "not in it" not in again.out and "program that grades them: sum" in again.out


def test_a_directory_goes_to_the_benchmark_named_and_never_to_one_of_the_same_name(tmp_path):
    task = tmp_path / "orders" / "t1"
    task.mkdir(parents=True)
    (task / "task.toml").write_text("[metadata]\n")
    push = ["benchmark", "push", str(tmp_path / "orders"), "--purpose", "comparison"]
    there = FakeApi({f"GET {ROUTE}": HAS})
    refused = se([*push, "--name", "orders", "--json"], home=tmp_path, api=there)
    assert refused.code == 2 and "--to orders" in refused.error()["message"] and not [one for one in there.sent if one.method == "POST"]
    nowhere = se([*push, "--to", "orders", "--json"], home=tmp_path, api=FakeApi({f"GET {ROUTE}": error(404, "dataset_not_found")}))
    assert nowhere.code == 2 and "no benchmark orders" in nowhere.error()["message"]
    assert se([*push, "--to", "orders", "--version", "1"], home=tmp_path, api=there).code == 2
    taken = {"benchmark_id": "bmk_1", "revision": 7, "count": 3, **NONE, "added": ["t1"]}
    api = FakeApi({f"GET {ROUTE}": HAS, "POST /v1/datasets/uploads": {"state": "ready", "upload_id": "u", "name": "orders", "questions": taken}})
    ran = se([*push, "--to", "orders"], home=tmp_path, api=api)
    assert ran.code == 0, ran.err
    body, = api.bodies("POST", "/v1/datasets/uploads")
    assert body["adds"] is True and "version" not in body and "auto_split" not in body
    assert "Saved: orders, revision 7" in ran.out and "1 added" in ran.out

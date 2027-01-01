"""A benchmark being written: what its page is told, and which directory it may read."""

import json
import shutil
import threading
from pathlib import Path

import httpx
from se_fake import se

from superevolve import panel
from superevolve.comparison import directory, versions
from superevolve.comparison_tasks import task_views
from superevolve.comparison_workflow import workflow
from superevolve.draft import read_draft


def write_task(root: Path, name: str, solve: str) -> Path:
    task = root / name
    for path, text in {
        "task.toml": '[metadata]\ntitle = "人设一致"\nscoring_criteria = "人设 60 分，文笔 40 分"\n', "instruction.md": "续写第 12 章。\n",
        "environment/前文.md": "林晚推开门。", "environment/se-environment.json": "{}", "solution/solve.sh": solve,
        "tests/标准答案.md": "她没有哭。", "tests/判分标准.md": "1. 林晚不哭", "tests/judge.py": "SECRET",
    }.items():
        (task / path).parent.mkdir(parents=True, exist_ok=True)
        (task / path).write_text(text, encoding="utf-8")
    return task


def test_a_task_is_read_as_a_person_reviews_it(tmp_path):
    write_task(tmp_path, "t1", "set -e\ncat > /app/reply.json <<'END'\n{\"reply\": \"她没有哭。\"}\nEND\n")
    write_task(tmp_path, "t2", "cat <<EOF > /app/a.md\n一\nEOF\ncat > /app/b.md <<EOF\n二\nEOF\n")
    (tmp_path / "notes").mkdir()
    draft = read_draft(tmp_path)
    one, two = draft["tasks"]
    assert (one["title"], one["prompt"], one["criteria"]) == ("人设一致", "续写第 12 章。", "人设 60 分，文笔 40 分")
    assert [(file["path"], file["text"]) for file in one["answer"]] == [("reply.json", '{"reply": "她没有哭。"}\n')]
    # The copy of the answer that the grader keeps is not a second thing to read, unless it differs.
    assert ([file["path"] for file in one["given"]], [file["path"] for file in one["rubric"]]) == (["前文.md"], ["判分标准.md"])
    assert [(file["path"], file["text"]) for file in two["answer"]] == [("a.md", "一\n"), ("b.md", "二\n")]
    assert "标准答案.md" in [file["path"] for file in two["rubric"]]
    assert "SECRET" not in json.dumps(draft)


def test_a_half_written_task_and_links_out_of_it_do_no_harm(tmp_path):
    outside = tmp_path / "secret.md"
    outside.write_text("SECRET")
    task = write_task(tmp_path / "bench", "t1", "")
    (task / "task.toml").write_text("[metadata\n")
    (task / "environment/link.md").symlink_to(outside)
    (task / "instruction.md").unlink()
    (task / "instruction.md").symlink_to(outside)
    draft = read_draft(tmp_path / "bench")
    assert draft["tasks"][0]["prompt"] == "" and "SECRET" not in json.dumps(draft)


def test_what_is_written_shows_in_the_table_of_every_stage(tmp_path):
    bench = tmp_path / "bench"
    write_task(bench, "t1", "cat > /app/out.csv <<'END'\na,b\n1,2\nEND\n")
    server = panel.Panel({"secret": "s3cret", "draft": str(bench)})
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with httpx.Client(base_url=f"http://{server.host}", trust_env=False) as client:
        assert client.get("/api/comparison/history").status_code == 403  # Nobody without the link's secret.
        client.get(panel.PAGE, params={"key": "s3cret"})
        listed = client.get("/api/comparison/history").json()
        assert listed["selected"] == "draft" and listed["filling"] is True and listed["versions"][0]["count"] == 1
        row = client.get("/api/comparison", params={"id": "draft"}).json()["rows"][0]
        assert "task" in row and "name" in row  # The column shows the name; the task opens under it.
        assert row["before_output"] == row["after_output"] == {"files": []}
        file = row["standard_output"]["files"][0]
        assert file["name"].endswith("out.csv") and client.get(file["url"]).text == "a,b\n1,2\n"
        assert client.get("/api/comparison/files/draft/1/standard/solve.sh").status_code == client.get("/api/comparison/files/draft/2/standard/x").status_code == 404
        write_task(bench, "t2", "")
        assert client.get("/api/comparison/history").json()["versions"][0]["count"] == 2
        shutil.rmtree(bench)
        assert client.get("/api/comparison/history").json()["problem"] == "draft_gone"
    server.shutdown()
    server.server_close()


def test_preview_says_what_is_not_written_yet(tmp_path):
    task = write_task(tmp_path / "bench", "t1", "")
    for which in (task, task.parent):
        ran = se(["benchmark", "preview", str(which), "--json"], home=tmp_path, api=None)
        assert ran.code == 0, ran.err
        assert json.loads(ran.out)["tasks"] == [{"id": "t1", "title": "人设一致", "missing": ["answer"], "hands_in": None}]
    assert se(["benchmark", "preview", str(task / "tests"), "--json"], home=tmp_path, api=None).code == 2


def test_the_expected_answer_settles_what_is_handed_in(tmp_path):
    def seen(solve, asked="把开头写到opening.md。", about="", name="t1"):
        task = write_task(tmp_path / name, "t1", solve)
        (task / "instruction.md").write_text(asked, encoding="utf-8")
        (task / "task.toml").write_text("[metadata]\n" + about, encoding="utf-8")
        told = se(["benchmark", "preview", str(task), "--name", name, "--json"], home=tmp_path, api=None)
        assert told.code == 0, told.err
        found = json.loads(told.out)["tasks"][0]
        return found["hands_in"], found.get("unclear")
    novel = "cat > /app/opening.md <<'END'\n雨。\nEND\n"
    assert seen(novel) == (["opening.md"], None)
    assert seen("cat > /app/se-response.json <<'END'\n{\"response\": \"雨\", \"tools\": []}\nEND\n", name="t2") == ([], None)
    # The question and the answer do not agree: said while it is being written, not found out in the table of a run.
    assert seen(novel, asked="写一个开头。", name="t3") == (None, ["opening.md"])
    assert seen(novel, asked="写一个开头。", about='deliverables = ["opening.md"]', name="t3") == (["opening.md"], None)
    assert seen(novel, about='deliverables = ["正文.md"]', name="t4") == (["正文.md"], ["正文.md"])
    # Declared after the table was made, it is known to the table too.
    root = directory(tmp_path)
    assert workflow(root, "t3", task_views(versions(root), "t3"))["questions"][0]["hands_in"] == ["opening.md"]

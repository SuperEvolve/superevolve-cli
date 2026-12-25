"""A benchmark being written: what its page is told, and which directory it may read."""

import json
import threading
from pathlib import Path

import httpx
from se_fake import se

from superevolve import panel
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


def test_a_page_reads_the_directory_of_its_link_only(tmp_path):
    write_task(tmp_path / "bench", "t1", "")
    server = panel.Panel({"secret": "s3cret", "console": "https://site.test", "eval": "https://eval.test", "key": "k"}, httpx.MockTransport(lambda _request: httpx.Response(200)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    mine = {"dir": str(tmp_path / "bench"), "sign": panel.signed("s3cret", str(tmp_path / "bench"))}
    with httpx.Client(base_url=f"http://{server.host}", trust_env=False) as client:
        assert client.get(panel.DRAFT, params=mine).status_code == 403  # nobody without the link's secret
        client.get(panel.PAGE, params={"key": "s3cret"})
        assert client.get(panel.DRAFT, params=mine).json()["tasks"][0]["id"] == "t1"
        assert client.get(panel.DRAFT, params={**mine, "dir": str(tmp_path)}).status_code == client.get(panel.DRAFT, params={"dir": mine["dir"]}).status_code == 403
        gone = str(tmp_path / "gone")
        assert client.get(panel.DRAFT, params={"dir": gone, "sign": panel.signed("s3cret", gone)}).status_code == 404
    server.shutdown()
    server.server_close()


def test_preview_says_what_is_not_written_yet(tmp_path):
    task = write_task(tmp_path / "bench", "t1", "")
    for which in (task, task.parent):
        ran = se(["benchmark", "preview", str(which), "--json"], home=tmp_path, api=None)
        assert ran.code == 0, ran.err
        assert json.loads(ran.out)["tasks"] == [{"id": "t1", "title": "人设一致", "missing": ["answer"]}]
    assert se(["benchmark", "preview", str(task / "tests"), "--json"], home=tmp_path, api=None).code == 2

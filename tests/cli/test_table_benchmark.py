"""A benchmark being written becomes a table that can be rated, and what was confirmed in it a benchmark that can be run."""
import json
import os
import subprocess
import sys
import threading
import tomllib
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from se_fake import se
from test_se_draft import write_task

from superevolve.commands.check import _static
from superevolve.comparison import directory
from superevolve.comparison_answers import Answers, mark
from superevolve.comparison_benchmark import build, has_table
from superevolve.comparison_rubrics import asked
from superevolve.comparison_scores import answers
from superevolve.draft import read_draft
from superevolve.static_check import check_benchmark_static

SAY = "#!/usr/bin/env bash\ncat > /app/se-response.json <<'END'\n{\"response\": \"%s\", \"tools\": []}\nEND\n"


@pytest.fixture
def bench(tmp_path):
    root = tmp_path / "webnovel"
    for name, says in (("t1", SAY % "She did not cry."), ("t2", SAY % "He laughed."), ("t3", "#!/usr/bin/env bash\ncat > /app/end.md <<'END'\nThe end.\nEND\n")):
        task = write_task(root, name, says)
        (task / "task.toml").write_text(f'[metadata]\ntitle = "Scene {name}"\nlanguage = "en"\n', encoding="utf-8")
        for one in (task / "tests").iterdir():
            one.unlink()
        (task / "environment/se-environment.json").unlink()
        (task / "instruction.md").write_text(f"Write scene {name}.\n", encoding="utf-8")
    return root


def run(home, *args):
    ran = se([*args, "--json"], home=home, api=None)
    assert ran.code == 0, ran.err + ran.out
    return json.loads(ran.out)


def preview(home, bench, *more):
    return run(home, "benchmark", "preview", str(bench), *more)


def rate(home, row, value="good", *more):
    return run(home, "benchmark", "review", "webnovel", str(row), "--rate", value, *more)


def criteria(root, *texts):
    return {key: {"state": "done", "criteria": [{"text": one} for one in texts]} for key in Answers(root, "webnovel").keys}


def test_a_draft_is_rated_and_keeps_its_ratings_when_it_is_read_again(tmp_path, bench):
    first = preview(tmp_path, bench)
    assert (first["task_id"], first["rows"]) == ("webnovel", 3) and has_table(directory(tmp_path), "webnovel")
    rate(tmp_path, 1)
    assert preview(tmp_path, bench)["view_id"] == first["view_id"]
    (bench / "t2/solution/solve.sh").write_text(SAY % "He wept.")
    again = preview(tmp_path, bench)
    assert again["view_id"] != first["view_id"] and [one["rating"] for one in again["ratings"]] == ["good"]
    known = Answers(directory(tmp_path), "webnovel")
    stands = [known.found[key][known.current(key)[0]] for key in known.keys]
    assert [one["rating"] for one in stands] == ["good", None, None] and stands[1]["answer"]["text"] == "He wept."


def test_an_answer_written_with_its_question_lacks_no_maker(tmp_path, bench):
    assert "make" not in preview(tmp_path, bench).get("must_fix", {})


def test_a_name_is_one_task(tmp_path, bench):
    preview(tmp_path, bench, "--name", "scenes")
    assert preview(tmp_path, bench)["task_id"] == "scenes"
    other = tmp_path / "other"
    write_task(other, "t1", SAY % "x")
    assert se(["benchmark", "preview", str(other), "--name", "scenes", "--json"], home=tmp_path, api=None).code == 2


def test_only_what_was_confirmed_goes_in(tmp_path, bench):
    preview(tmp_path, bench)
    rate(tmp_path, 1)
    rate(tmp_path, 3)
    root, into = directory(tmp_path), tmp_path / "out"
    made = build(root, "webnovel", criteria(root, "She stays calm", "No narrator praise"), into, language="en", environment="workspace@v1")
    assert (made.tasks, [one["case"] for one in made.left_out], made.sample) == (["t1", "t3"], ["t2"], ["t1", "t3"])
    assert check_benchmark_static(into).passed, [one.errors for one in check_benchmark_static(into).tasks]
    settings = tomllib.loads((into / "t1/task.toml").read_text())
    assert settings["metadata"]["scoring_criteria"] == "She stays calm\nNo narrator praise" and settings["verifier"]["env"]["JUDGE_MODEL"] == "${JUDGE_MODEL}"
    assert json.loads((into / "t1/environment/se-environment.json").read_text()) == {"ref": "workspace@v1"} and (into / "t1/environment/前文.md").is_file()  # What was written stays.
    assert json.loads((into / "t1/tests/criteria.json").read_text())["files"] == [] and json.loads((into / "t3/tests/criteria.json").read_text())["files"] == ["/app/end.md"]
    # A file is gone with the machine unless task.toml lists it; the table of a run shows the one the answer consists of.
    kept = tomllib.loads((into / "t3/task.toml").read_text())
    assert (kept["artifacts"], kept["metadata"]["deliverables"]) == ([{"source": "/app/end.md", "destination": "end.md"}], ["end.md"])
    assert not settings.get("artifacts") and "deliverables" not in settings["metadata"]
    # Read back, the benchmark says what the table does.
    assert [one["answer"][0]["text"].strip() for one in read_draft(into)["tasks"]][1] == "The end."
    assert not build(root, "webnovel", {}, tmp_path / "none").tasks


def test_a_task_graded_by_running_needs_no_answer(tmp_path, bench):
    (bench / "t1/tests/test.sh").write_text("#!/usr/bin/env bash\necho 1 > /logs/verifier/reward.txt\n")
    (bench / "t1/solution/solve.sh").unlink()
    (bench / "t2/tests/test.sh").write_text("#!/usr/bin/env bash\necho 1 > /logs/verifier/reward.txt\n")
    preview(tmp_path, bench)
    made = build(directory(tmp_path), "webnovel", {}, tmp_path / "out")
    assert made.tasks == made.own_grading == made.sample == ["t1", "t2"] and [one["case"] for one in made.left_out] == ["t3"]
    assert not (tmp_path / "out/t1/solution/solve.sh").exists()
    root, known = directory(tmp_path), Answers(directory(tmp_path), "webnovel")
    key = known.keys[1]
    assert mark(root, "webnovel", key, known.current(key)[0], value="bad")
    assert build(directory(tmp_path), "webnovel", {}, tmp_path / "again").tasks == ["t1"]


def warned(directory):
    return [one.task_id for one in _static(directory, require_solution=False).tasks if any("not kept" in warning for warning in one.warnings)]


def test_a_task_with_its_own_grading_keeps_it(tmp_path, bench):
    (bench / "t1/tests/test.sh").write_text("#!/usr/bin/env bash\necho 1 > /logs/verifier/reward.txt\n")
    preview(tmp_path, bench)
    rate(tmp_path, 1)
    root = directory(tmp_path)
    made = build(root, "webnovel", {}, tmp_path / "out")
    assert made.tasks == made.own_grading == made.sample == ["t1"]
    assert (tmp_path / "out/t1/tests/test.sh").read_text() == (bench / "t1/tests/test.sh").read_text()
    (bench / "t3/tests/test.sh").write_text("#!/usr/bin/env bash\necho 1 > /logs/verifier/reward.txt\n")
    (bench / "t3/instruction.md").write_text("Write it to /app/end.md\n")
    assert warned(bench) == ["t3"]
    preview(tmp_path, bench)
    build(root, "webnovel", {}, tmp_path / "more")
    assert tomllib.loads((tmp_path / "more/t3/task.toml").read_text())["artifacts"] == [{"source": "/app/end.md", "destination": "end.md"}]
    assert warned(tmp_path / "more") == []


@pytest.mark.parametrize(("said", "score", "code"), [
    ('```json\n{"scores": [{"n": 1, "reason": "calm", "score": 100}, {"n": 2, "reason": "praised once", "score": 50}]}\n```', "0.75", 0),
    ('{"scores": [{"n": 1, "reason": "calm", "score": 100}]}', None, 1),
])
def test_the_judge_scores_each_criterion_or_fails_without_a_score(tmp_path, bench, said, score, code):
    preview(tmp_path, bench)
    rate(tmp_path, 1)
    root, into = directory(tmp_path), tmp_path / "out"
    build(root, "webnovel", criteria(root, "She stays calm", "No narrator praise"), into, language="en")

    class Model(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["content-length"]))
            body = json.dumps({"choices": [{"message": {"content": said}}]}).encode()
            self.send_response(200)
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            pass
    server = HTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    logs, tests = tmp_path / "logs", into / "t1/tests"
    logs.mkdir()
    script = tmp_path / "judge.py"
    script.write_text((tests / "judge.py").read_text().replace("/logs/verifier", str(logs)).replace("/tests/", f"{tests}/"))
    reply = tmp_path / "reply.json"
    env = {**os.environ, "OPENAI_BASE_URL": f"http://127.0.0.1:{server.server_port}", "OPENAI_API_KEY": "k", "JUDGE_MODEL": "m", "SE_RESPONSE_FILE": str(reply), "NO_PROXY": "*"}
    subprocess.run([sys.executable, script], env=env, check=True)  # Nothing handed in.
    assert (logs / "reward.txt").read_text() == "0"
    (logs / "reward.txt").unlink()
    reply.write_text(json.dumps({"response": "She did not cry.", "tools": []}))
    assert subprocess.run([sys.executable, script], env=env, capture_output=True, check=False).returncode == code
    server.shutdown()
    server.server_close()
    assert ((logs / "reward.txt").read_text() if (logs / "reward.txt").exists() else None) == score
    if score:
        kept = json.loads((logs / "reward-details.json").read_text())["answer"]["criteria"]
        assert [(one["description"], one["value"], one["reasoning"]) for one in kept] == [("She stays calm", 1.0, "calm"), ("No narrator praise", 0.5, "praised once")]


def test_what_a_file_says_is_there_to_write_criteria_from(tmp_path, bench):
    (bench / "t3/solution/solve.sh").write_text("#!/usr/bin/env bash\ncat > /app/out.csv <<'END'\na,b\n1,2\nEND\n")
    page = preview(tmp_path, bench)
    row = run(tmp_path, "benchmark", "review", "webnovel", "3")
    assert "a,b\n1,2" in json.dumps(row, ensure_ascii=False).replace("\\n", "\n") and page["files"]["with_files"] == 1


def test_a_question_nobody_ran_yet_has_one_answer(tmp_path, bench):
    preview(tmp_path, bench)
    root = directory(tmp_path)
    assert [len(one) for one in Answers(root, "webnovel").found.values()] == [1, 1, 1]  # The expected one, not the empty cell beside it.
    assert next([one["text"] for one in each["answers"]] for each in asked(root, "webnovel").values()) == ["She did not cry."]
    view = Answers(root, "webnovel").plan["source"]
    assert answers(root, "webnovel", view, "after") == {}


def test_a_reviewed_table_is_kept_whole(tmp_path, bench, monkeypatch):
    from superevolve.commands import table_push
    from superevolve.commands.benchmark_policy import select_split
    from superevolve.output import Result
    preview(tmp_path, bench)
    for row in (1, 2, 3):
        rate(tmp_path, row)
    root, seen = directory(tmp_path), {}

    async def push(_context, args):
        select_split(args, "", Path(args.directory))
        seen[args.purpose] = args.auto_split
        return Result(data={}, exit_code=1)
    monkeypatch.setattr(table_push, "signed_in", lambda _context: {"eval": "https://x.invalid"})
    monkeypatch.setattr(table_push, "bring_together", lambda *_args, **_more: True)
    monkeypatch.setattr(table_push, "sync", lambda *_args: None)
    monkeypatch.setattr(table_push, "rubrics", lambda *_args: criteria(root, "She stays calm"))
    monkeypatch.setattr(table_push, "push_command", push)

    async def environment(_client):
        return None
    monkeypatch.setattr(table_push, "_environment", environment)
    for more in ([], ["--purpose", "evolution"]):
        se(["benchmark", "push", "webnovel", "--version", "0.1.0", *more, "--json"], home=tmp_path, api=None, env={"SE_API": "https://api.test", "SE_KEY": "k"})
    assert seen == {"comparison": "train=1", "evolution": "train=0.6,dev=0.2,test=0.2"}

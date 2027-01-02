"""A benchmark being written becomes a table that can be rated, and what was confirmed in it a benchmark that can be run."""
import json

import pytest
from se_fake import se
from test_se_draft import write_task

from superevolve.comparison import directory
from superevolve.comparison_answers import Answers
from superevolve.comparison_rubrics import asked
from superevolve.comparison_scores import answers
from superevolve.comparison_tasks import has_table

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
    return run(home, "table", "review", "webnovel", str(row), "--rate", value, *more)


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


def test_what_a_file_says_is_there_to_write_criteria_from(tmp_path, bench):
    (bench / "t3/solution/solve.sh").write_text("#!/usr/bin/env bash\ncat > /app/out.csv <<'END'\na,b\n1,2\nEND\n")
    page = preview(tmp_path, bench)
    row = run(tmp_path, "table", "review", "webnovel", "3")
    assert "a,b\n1,2" in json.dumps(row, ensure_ascii=False).replace("\\n", "\n") and page["files"]["with_files"] == 1


def test_a_question_nobody_ran_yet_has_one_answer(tmp_path, bench):
    preview(tmp_path, bench)
    root = directory(tmp_path)
    assert [len(one) for one in Answers(root, "webnovel").found.values()] == [1, 1, 1]  # The expected one, not the empty cell beside it.
    assert next([one["text"] for one in each["answers"]] for each in asked(root, "webnovel").values()) == ["She did not cry."]
    view = Answers(root, "webnovel").plan["source"]
    assert answers(root, "webnovel", view, "after") == {}



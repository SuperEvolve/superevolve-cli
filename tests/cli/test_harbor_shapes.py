"""The ways the benchmarks written for Harbor hand in an answer and write down a verdict, each as its own data set does
it, in words of our own: their texts are not to be copied. scripts/harbor_datasets.py looks at the real ones."""

import json

import pytest

from superevolve.comparison_evals import (
    about_task,
    delivered,
    hand_over,
    judged,
    said,
    said_in,
    solved,
    wanted,
)

WORDS = {"passed": "yes", "failed": "no", "partly": "partly", "missing": "nothing", "negated": "not: {item}"}


def task_of(root, files):
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text) if isinstance(text, bytes) else path.write_text(text)
    return root


PATCH = "diff --git a/x b/x\n-old\n+new\n"

@pytest.mark.parametrize("files,answer", [
    pytest.param({"solve.sh": "cat > /app/a.json <<'END'\n{}\nEND\n"}, {"a.json": "{}\n"}, id="written-out"),
    pytest.param({"solve.sh": "cat <<'END' > /app/a.txt\n12\nEND\n"}, {"a.txt": "12\n"}, id="written-out-other-way"),
    pytest.param({"solve.sh": 'mkdir -p /app\necho "204" > /app/answer.txt\n'}, {"answer.txt": "204"}, id="echo"),
    pytest.param({"solve.sh": "echo '$C = 4$' > /app/answer.txt"}, {"answer.txt": "$C = 4$"}, id="echo-of-a-formula"),
    pytest.param({"solve.sh": "printf '%s\\n' 'B' > /app/answer.txt"}, {"answer.txt": "B"}, id="printf"),
    pytest.param({"solve.sh": "cp /solution/truth.txt /app/answer.txt\n", "truth.txt": "red", "steps.txt": "7"}, {"answer.txt": "red"}, id="copied"),
    pytest.param({"solve.sh": 'cp "$SOLUTION_DIR/book.xlsx" /app/out/\n', "book.xlsx": b"PK\0"}, {"book.xlsx": None}, id="copied-and-not-text"),
    pytest.param({"solve.sh": "git apply --whitespace=nowarn /solution/fix.patch\n", "fix.patch": PATCH}, {"fix.patch": PATCH}, id="patch-applied"),
    pytest.param({"solve.sh": f"cat > /tmp/p.diff <<'END'\n{PATCH}END\napply_patch /tmp/p.diff\n"}, {"p.diff": PATCH}, id="patch-written-out"),
    pytest.param({"solve.sh": "python3 convert.py /solution/gold_answer.csv /app/out.md\n", "gold_answer.csv": "a,b\n"}, {"gold_answer.csv": "a,b\n"}, id="called-the-answer"),
    pytest.param({"answer.md": "Words"}, {"answer.md": "Words"}, id="only-beside"),
    # What is not the answer is not shown as one.
    pytest.param({"solve.sh": f"cat > /app/bug.diff <<'END'\n{PATCH}END\ngit apply --reverse /app/bug.diff\n"}, {}, id="takes-back-the-fault"),
    pytest.param({"solve.sh": "python3 - <<'END'\nopen('/solution/task_metadata.json')\nEND\n", "task_metadata.json": '{"answer": "x"}'}, {}, id="works-from-a-file"),
    pytest.param({"solve.sh": "cat > /root/solve_it.py <<'END'\nrun()\nEND\npython3 /root/solve_it.py\n"}, {}, id="writes-a-script-to-run"),
    pytest.param({"solve.sh": 'printf "%s" "$ANSWER" > /app/answer.txt\n'}, {}, id="filled-in-by-the-shell"),
    pytest.param({"solve.sh": "echo 'one' > /app/a.txt\necho 'two' >> /app/a.txt\n"}, {}, id="added-to-afterwards"),
    pytest.param({"solve.sh": "echo 1 > /logs/verifier/reward.txt\n"}, {}, id="only-a-reward"),
])
def test_the_answer_is_what_the_solution_hands_in(tmp_path, files, answer):
    task_of(tmp_path, {"task.toml": "", "instruction.md": "Do it", **{f"solution/{name}": text for name, text in files.items()}})
    found = solved(tmp_path)
    assert {one["path"]: one.get("text") for one in found} == answer
    assert all(("text" in one) != ("file" in one) for one in found)


def test_a_script_asked_for_is_the_answer_though_it_is_tried_out(tmp_path):
    task_of(tmp_path, {"task.toml": "", "instruction.md": "Write solver.py", "solution/solve.sh": "cat > /app/solver.py <<'END'\nx = 1\nEND\npython3 /app/solver.py\n"})
    assert [one["path"] for one in solved(tmp_path)] == ["solver.py"]


SUMMARY = "=== short test summary info ===\n"

@pytest.mark.parametrize("out,names", [
    pytest.param(f"{SUMMARY}PASSED ../tests/test_o.py::test_a\nFAILED ../tests/test_o.py::test_b - no\n=== 1 failed, 1 passed in 0.12s ===\n", {"test_a": 100, "test_b": 0}, id="-rA"),
    pytest.param("../tests/test_o.py::test_a PASSED   [ 50%]\n../tests/test_o.py::test_b FAILED   [100%]\n"
                 f"{SUMMARY}FAILED ../tests/test_o.py::test_b - no\n=== 1 failed, 1 passed in 0.12s ===\n", {"test_a": 100, "test_b": 0}, id="-v"),
    pytest.param("\x1b[32mPASSED\x1b[0m t/test_o.py::\x1b[1mtest_a[x y]\x1b[0m\n=== 1 passed in 1.0s ===\n", {"test_a[x y]": 100}, id="coloured"),
    pytest.param("PASSED a/test_x.py::test_a\nPASSED a/test_y.py::test_a\n=== 2 passed in 1.0s ===\n", {"test_x.py::test_a": 100, "test_y.py::test_a": 100}, id="same-name-twice"),
    # Only the failures are named: shown as the whole list, they would say that nothing passed.
    pytest.param(f"{SUMMARY}FAILED t/test_o.py::test_b - no\n=== 1 failed, 8 passed in 0.12s ===\n", {}, id="only-failures-named"),
])
@pytest.mark.parametrize("name", ["test-stdout.txt", "test-output.txt"])
def test_tests_are_read_from_whatever_the_judge_kept_of_pytest(out, names, name):
    criteria, scores = judged(None, [({f"verifier/{name}": out}, 50)], WORDS)
    assert dict(zip(criteria, [one["score"] for one in scores[0] or []], strict=True)) == names


def detail(*criteria, **more):
    return {"score": 0.5, "kind": "programmatic", "criteria": [{"name": name, "value": value, "raw": value, "weight": 1.0, **extra} for name, value, extra in criteria], **more}


def test_the_details_of_harbors_grading_kit_are_the_criteria():
    report = {"structure": detail(("a", 1.0, {"description": "The file is there"})),
              "quality": {"kind": "group", "score": 0.5, "components": [{"name": "judge", "weight": 1.0, "detail": detail(
                  ("b", 0.5, {"description": "It reads well", "reasoning": "Half of it does"}), ("c", 0.0, {"error": "judge timed out"}), ("d", 1.0, {"description": "It makes things up", "negate": True}))}]}}
    criteria, scores = judged(None, [({"verifier/reward-details.json": json.dumps(report)}, 50), ({}, None)], WORDS)
    assert criteria == ["The file is there", "It reads well", "c", "not: It makes things up"]
    assert scores == [[{"score": 100, "reason": "yes"}, {"score": 50, "reason": "Half of it does"}, {"score": None, "reason": "judge timed out"}, {"score": 100, "reason": "yes"}], None]


def test_two_criteria_of_one_name_are_both_kept():
    report = {"structure": detail(("file_contains:a.py", 1.0, {"description": "a.py has one"}), ("file_contains:a.py", 0.0, {"description": "a.py has two"}))}
    criteria, scores = judged(None, [({"verifier/reward-details.json": json.dumps(report)}, 50)] * 2, WORDS)
    assert criteria == ["a.py has one", "a.py has two"] and [[one["score"] for one in side] for side in scores] == [[100, 0]] * 2


def test_a_test_report_says_what_was_found_and_a_test_not_run_is_not_failed():
    tests = [{"name": "t.py::test_a", "status": "failed", "message": "The test failed in the call phase", "trace": ">  assert x\nE       AssertionError: no file\nE       assert False"},
             {"name": "t.py::test_b", "status": "skipped"}, {"name": "t.py::test_c", "status": "passed"}]
    criteria, scores = judged(None, [({"verifier/ctrf.json": json.dumps({"results": {"tests": tests}})}, 0)], WORDS)
    assert criteria == ["test_a", "test_b", "test_c"]
    assert scores == [[{"score": 0, "reason": "no file"}, {"score": None, "reason": "nothing"}, {"score": 100, "reason": "yes"}]]


def test_the_items_written_down_for_the_kit_show_before_anything_is_judged(tmp_path):
    task_of(tmp_path, {"tests/judge.toml": '[judge]\njudge = "m"\n[[criterion]]\nname = "c-1"\ndescription = "Names the market"\n[[criterion]]\nname = "c-2"\ndescription = "Gives a date"\n'})
    assert judged(tmp_path, [({}, None)], WORDS) == (["Names the market", "Gives a date"], [None])


def test_a_verdict_with_no_items_is_handed_over(tmp_path):
    task_of(tmp_path / "t", {"tests/llm_judge.py": "ask()", "tests/ground_truth.json": "{}"})
    texts = {"verifier/grading_details.json": '{"grade": "CORRECT", "reward": 1.0}'}
    assert judged(tmp_path / "t", [(texts, 100)], WORDS) == ([], [None])
    assert hand_over(tmp_path / "t", {"before": texts}, tmp_path / "out") == ["before", "tests"]


STEPS = {"task.toml": '[[steps]]\nname = "write"\n[[steps]]\nname = "append"\n',
         "steps/write/instruction.md": "Write it", "steps/append/instruction.md": "Add to it",
         "steps/write/solution/solve.sh": "echo 'one' > /app/a.txt\n", "steps/append/solution/solve.sh": "echo 'two' > /app/a.txt\n",
         "steps/write/tests/test.sh": "pytest", "steps/append/tests/test.sh": "pytest"}


def test_a_task_done_in_steps_shows_all_of_them_in_order(tmp_path):
    task = task_of(tmp_path / "t", STEPS)
    assert about_task(task)["title"] == "Write it"
    assert about_task(task)["task"] == "## write\n\nWrite it\n\n## append\n\nAdd to it"
    assert [(one["path"], one["text"]) for one in solved(task)] == [("write/a.txt", "one"), ("append/a.txt", "two")]
    task_of(tmp_path / "u", {**STEPS, "steps/append/solution/solve.sh": "echo 'two' >> /app/a.txt\n"})
    assert solved(tmp_path / "u") == []  # The first step's file is not the answer to the whole.
    listed = [("steps/write/artifacts/logs/artifacts/a.txt", 1), ("steps/append/artifacts/app/a.txt", 1), ("steps/write/artifacts/manifest.json", 1), ("steps/write/verifier/test-stdout.txt", 1)]
    assert {name for _path, name in delivered(listed)[0]} == {"write/a.txt", "append/app/a.txt"}
    assert wanted(listed) == ["steps/write/verifier/test-stdout.txt"]
    ok = "PASSED t.py::test_a\n=== 1 passed in 1s ===\n"
    both = {"steps/write/verifier/test-stdout.txt": ok, "steps/append/verifier/test-stdout.txt": ok.replace("PASSED", "FAILED").replace("passed", "failed")}
    stopped = {"steps/write/verifier/test-stdout.txt": ok}  # It fell short of the first step's least reward.
    criteria, scores = judged(task, [(both, 50), (stopped, 100)], WORDS)
    assert criteria == ["write: test_a", "append: test_a"]
    assert [[one["score"] for one in side] for side in scores] == [[100, 0], [100, None]]
    spoke = {f"steps/{step}/agent/trajectory.json": json.dumps({"steps": [{"source": "user", "message": "go"}, {"source": "agent", "message": step}]}) for step in ("write", "append")}
    assert "## write\n\nwrite" in said(spoke)[1] and "steps" in hand_over(task, {}, tmp_path / "out")


def test_a_step_whose_verdict_is_not_understood_leaves_the_whole_to_be_read(tmp_path):
    texts = {"steps/write/verifier/test-stdout.txt": "PASSED t.py::test_a\n", "steps/append/verifier/reward.txt": "1"}
    assert judged(task_of(tmp_path, STEPS), [(texts, 100)], WORDS) == ([], [None])


def test_a_task_without_a_title_goes_by_the_short_line_it_opens_with():
    from superevolve.comparison_evals import heading
    assert heading("# Sort the file\n\nWrite it to /app/out.txt.") == "Sort the file"
    assert [heading(text) for text in ("Sort the file", "Sort the file.\nThen stop.", "x" * 41 + "\ny")] == ["", "", ""]


def test_a_solution_of_one_text_is_read_and_a_form_is_no_answer():
    head = "| Name | What it is |"
    full = head + "\n| --- | --- |\n| one | two |"
    said = [json.dumps({"response": text, "tools": tools}) for text, tools in ((head, []), (full, []), ("yes", ["a tool"]))]
    assert [said_in("se-response.json", one) for one in said] == ["", full, None]
    assert [said_in("a.md", " yes "), said_in("a.csv", "a,b"), said_in("a.json", '{"a": "1", "b": "2"}')] == ["yes", None, None]

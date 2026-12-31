"""The ways the benchmarks written for Harbor hand in an answer, each as its own data set does it, in words of our own: their texts are not to be copied. A verdict is read by the evaluation service, and tested there."""

import pytest

from superevolve.draft import answers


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
    assert {one.name: one.text for one in answers(tmp_path)} == answer


def test_a_script_asked_for_is_the_answer_though_it_is_tried_out(tmp_path):
    task_of(tmp_path, {"task.toml": "", "instruction.md": "Write solver.py", "solution/solve.sh": "cat > /app/solver.py <<'END'\nx = 1\nEND\npython3 /app/solver.py\n"})
    assert [one.name for one in answers(tmp_path)] == ["solver.py"]

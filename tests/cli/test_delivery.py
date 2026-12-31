import json

import pytest

from superevolve.static_check import delivery_errors


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value if isinstance(value, str) else json.dumps(value))


@pytest.mark.parametrize("path", ["../a", "tests/x", "/tmp/y", "solution/a", "verifier/reward.txt", "agent/trajectory.json"])
def test_no_private_material_in_delivery(path):
    assert delivery_errors({"deliverables": [path]})


def test_only_arena_tasks_can_omit_numeric_rewards_and_modes_cannot_mix(tmp_path):
    from superevolve.static_check import check_benchmark_static, check_task_static

    bench = tmp_path
    task = bench / "story"
    for name, prompt in (("story", "写一章都市网文的开头"), ("score", "逐单核对退换货金额")):
        directory = bench / name
        write(directory / "instruction.md", prompt)
        write(directory / "environment/se-environment.json", {"ref": "workspace@v1"})
        write(directory / "tests/test.sh", "#!/bin/sh\nexit 0\n")
        (directory / "tests/test.sh").chmod(0o755)
    write(task / "task.toml", '[metadata]\nevaluation_mode="arena"\nartifact_type="markdown"\ndeliverables=["正文.md"]\nreview_expectation="开场有冲突"\n')
    write(bench / "score/task.toml", '[metadata]\nreward_type="binary"')
    assert check_task_static(task).passed
    assert not check_task_static(bench / "score").passed
    write(bench / "score/tests/test.sh", "#!/bin/sh\necho 0 > /logs/verifier/reward.txt\n")
    assert check_task_static(bench / "score").passed
    assert not check_benchmark_static(bench).passed


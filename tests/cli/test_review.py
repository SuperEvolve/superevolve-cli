"""Evidence boundaries in a local comparison."""
import json

import pytest

from superevolve.comparison import snapshot
from superevolve.draft import read_task
from superevolve.errors import CliError
from superevolve.review import review_pair
from superevolve.static_check import delivery_errors


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value if isinstance(value, str) else json.dumps(value))


@pytest.fixture
def pair(tmp_path):
    bench, left, right = [tmp_path / name for name in ("bench", "model-a", "model-b")]
    for directory in (bench, left, right):
        (directory / "story").mkdir(parents=True)
    write(bench / "story/task.toml", '[metadata]\nevaluation_mode="arena"\nartifact_type="markdown"\n'
          'deliverables=["正文.md"]\ntitle="开头"\nreview_expectation="开场有冲突"\n')
    return bench, left, right


@pytest.mark.parametrize("archive", ["artifacts/logs/artifacts", "artifacts"])
def test_arena_review_separates_expected_work_from_reference_and_voting(pair, archive):
    bench, left, right = pair
    task = read_task(bench / "story")
    assert task["delivery"]["has_reference"] is False
    for root, folder in ((left, "logs/artifacts"), (right, archive)):
        write(root / "story" / folder / "正文.md", root.name[-1] + "正文")
        write(root / "story" / folder / "notes.md", "PRIVATE")
    write(left / "story/status.json", {"error_type": "RewardFileNotFoundError"})
    result = review_pair(*pair, "model-a", ["model-a", "model-b"])
    raw, count = snapshot(result)
    assert count == 1 and all(s not in raw for s in ("model-a", "model-b", "private_slots", "PRIVATE"))
    item = result["rows"][0]
    assert [item["before"], item["after"]] == [["a正文", "b正文"][i] for i in result["private_slots"]["story"]]
    assert item["group"] == "Pending preference" and item["context"] == "开场有冲突"


def test_identical_works_do_not_ask_the_reader_to_pick_a_winner(pair):
    for root in pair[1:]:
        write(root / "story/logs/artifacts/正文.md", "同一份正文")
    result = review_pair(*pair, None, None)
    assert result["private_slots"] == {}
    assert result["rows"][0]["group"] == "Identical works · no choice needed"


def test_failed_empty_or_symlinked_work_cannot_be_chosen(pair):
    _bench, left, right = pair
    write(left / "story/status.json", {"error_type": "SandboxException"})
    write(left / "story/logs/artifacts/正文.md", "partial")
    write(right / "story/logs/artifacts/notes.md", "PRIVATE")
    (right / "story/logs/artifacts/正文.md").symlink_to("notes.md")
    result = review_pair(*pair, None, None)
    raw, _count = snapshot(result)
    assert "PRIVATE" not in raw and "partial" not in raw
    assert "Environment failed" in raw and "Not enough works" in raw and result["private_slots"] == {}
    write(left / "story/status.json", {"holdout": True})
    with pytest.raises(CliError):
        review_pair(*pair, None, None)


def test_business_objects_follow_declared_order_and_keep_the_group_failure(pair):
    bench, left, right = pair
    write(bench / "story/task.toml", '[metadata]\ntitle="挂在同一题的名字"')
    spec = [{"id": key, "label": "same", "expectation": key} for key in ["B15", "B13"]]
    write(bench / "story/tests/review.json", spec)
    item = {"title": "first", "tags": ["tag"], "description": "desc", "issues": ["identical"]}
    write(left / "story/logs/verifier/reward_detail.json", {"items": {"B13": item}, "batch": False})
    write(right / "story/verifier/reward_detail.json", {"items": {"B13": item, "B15": item}, "batch": True})
    result = review_pair(*pair, None, None)
    first, second = result["rows"]
    assert "B15" in first["context"] and "B13" in second["context"]
    assert "Incomplete batch" in first["before"] and "identical" in second["after"]
    write(bench / "story/tests/review.json", [spec[0], spec[0]])
    with pytest.raises(CliError):
        review_pair(*pair, None, None)


@pytest.mark.parametrize("path", ["../a", "tests/x", "/tmp/y", "solution/a", "verifier/reward.txt", "agent/trajectory.json"])
def test_no_private_material_in_delivery(path):
    assert delivery_errors({"deliverables": [path]})


def test_only_arena_tasks_can_omit_numeric_rewards_and_modes_cannot_mix(pair):
    from superevolve.static_check import check_benchmark_static, check_task_static

    bench = pair[0]
    task = bench / "story"
    for name, prompt in (("story", "写一章都市网文的开头"), ("score", "逐单核对退换货金额")):
        directory = bench / name
        write(directory / "instruction.md", prompt)
        write(directory / "environment/se-environment.json", {"ref": "workspace@v1"})
        write(directory / "tests/test.sh", "#!/bin/sh\nexit 0\n")
        (directory / "tests/test.sh").chmod(0o755)
    write(bench / "score/task.toml", '[metadata]\nreward_type="binary"')
    assert check_task_static(task).passed
    assert not check_task_static(bench / "score").passed
    write(bench / "score/tests/test.sh", "#!/bin/sh\necho 0 > /logs/verifier/reward.txt\n")
    assert check_task_static(bench / "score").passed
    assert not check_benchmark_static(bench).passed


def test_hidden_sources_and_two_unequal_row_orders_preserve_the_original(tmp_path):
    from superevolve.comparison import (
        identity,
        read,
        save,
        save_slots,
        versions,
        with_artifacts,
    )
    from superevolve.review_index import identified, link_review

    page, _ = snapshot({"title": "old", "columns": ["Task", "A", "B"], "rows": [
        {"original": "First", "before": "X1", "after": "Y1"},
        {"original": "Second", "before": "Y2", "after": "X2"},
    ]})
    save(tmp_path, page)
    saved = versions(tmp_path)[0]["saved"]
    assert identified(tmp_path, page) is None
    save_slots(tmp_path, page, {"first": [0, 1], "second": [1, 0]})
    link_review(tmp_path, page, "Writing", "blind", tasks=["first", "second"], labels=["Writer X", "Writer Y"])
    history = versions(tmp_path)
    assert history[0]["title"] == "Writing" and history[0]["saved"] == saved and history[0]["canIdentify"]
    assert "Writer X" not in json.dumps(history) and with_artifacts(tmp_path, page) == page
    named = json.loads(identified(tmp_path, page))
    assert named["columns"] == ["Task", "Writer X", "Writer Y"]
    assert [(r["before"], r["after"]) for r in named["rows"]] == [("X1", "Y1"), ("X2", "Y2")]
    assert read(tmp_path, identity(page)) == page
    (tmp_path / "private-slots" / (identity(page) + ".json")).unlink()
    assert not versions(tmp_path)[0]["canIdentify"] and identified(tmp_path, page) is None

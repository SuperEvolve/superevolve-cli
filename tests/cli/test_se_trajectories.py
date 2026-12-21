"""se trajectory import: redacted again, the format told from the lines, converted by supereval-to-atif
(here a stand-in on the PATH that writes one step a line), stored as one directory."""

import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest
import zstandard
from se_fake import se

from superevolve.trajectories import Request, import_trajectory
from superevolve_redaction import default_choices, load_rules

# Stands in for the supereval-to-atif converter: one user step a non-empty line, plus a field put together
# from the records (as Claude Code's converter collects every cwd), which only the last pass sees.
CONVERTER = """#!{python}
import json, sys
fmt, src, out = sys.argv[1:4]
text = open(src, encoding="utf-8").read()
open(sys.argv[0] + ".calls", "a").write(fmt + "\\n")
json.dump({{"environ": sorted(__import__("os").environ), "output": out}}, open(sys.argv[0] + ".seen", "w"))
if "CRASH" in text:
    sys.stderr.write("Traceback: it broke on carol@corp-mail.test\\n")
    sys.exit(3)
if "BADSHAPE" in text:
    print(json.dumps({{"ok": True}}))
    sys.exit(0)
if "KILLED" in text:
    import os, signal
    os.kill(os.getpid(), signal.SIGKILL)
if "NOCONVERT" in text:
    print(json.dumps({{"ok": False, "code": "dsh_session_empty", "message": "holds no message from carol@corp-mail.test"}}))
    sys.exit(1)
if fmt == "atif" and '"agent"' not in text:
    print(json.dumps({{"ok": False, "code": "atif_invalid", "message": "agent: Field required"}}))
    sys.exit(1)
steps = [{{"step_id": n + 1, "source": "user", "message": line}} for n, line in enumerate(l for l in text.splitlines() if l.strip())]
trajectory = {{"schema_version": "ATIF-v1.7", "agent": {{"name": fmt, "version": "1", "extra": {{"cwds": ["/Users/zoe/proj"]}}}}, "steps": steps}}
if "NOFILE" not in text:
    open(out, "w", encoding="utf-8").write(json.dumps(trajectory, ensure_ascii=False, indent=2))
result = {{"ok": True, "format": fmt, "harbor_version": "0.26.0", "steps": len(steps), "agent": {{"name": fmt, "version": "1", "model_name": None}},
          "bad_lines": text.count("BADLINE"), "dropped": {{"queue-operation": 1}}, "duplicates": 0, "left_out": {{}}}}
print(json.dumps(result))
"""

CLAUDE = [
    {"type": "queue-operation", "operation": "enqueue", "sessionId": "s1"},
    {"type": "user", "uuid": "u1", "sessionId": "s1", "cwd": "/Users/alice/proj", "message": {"role": "user", "content": "mail alice.zhang@corp-mail.test"}},
    {"type": "assistant", "uuid": "u2", "sessionId": "s1", "message": {"role": "assistant", "content": [{"type": "text", "text": "ok"}]}},
]


def jsonl(records: list[dict]) -> str:
    return "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records)


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    converter = bin_dir / "supereval-to-atif"
    converter.write_text(CONVERTER.format(python=sys.executable))
    converter.chmod(0o755)
    return {"PATH": str(bin_dir)}


def run(tmp_path: Path, env: dict[str, str], content: str | bytes, *flags: str, name: str = "session.jsonl", stdin: str = ""):
    source = tmp_path / name
    if isinstance(content, bytes):
        source.write_bytes(content)
    else:
        source.write_text(content, encoding="utf-8")
    return se(["trajectory", "import", str(source), "-o", str(tmp_path / "out"), "--json", *flags], home=tmp_path / "home", env=env, cwd=tmp_path, stdin=stdin)


def stored(tmp_path: Path) -> Path:
    (directory,) = (tmp_path / "out").iterdir()
    return directory


def calls(env: dict[str, str]) -> list[str]:
    path = Path(env["PATH"]) / "supereval-to-atif.calls"
    return path.read_text().split() if path.exists() else []


def test_a_claude_code_session_is_redacted_converted_and_redacted_again(tmp_path, env):
    ran = run(tmp_path, env, jsonl(CLAUDE))
    assert ran.code == 0, ran.err
    result = ran.json()
    directory = stored(tmp_path)
    assert result["path"] == str(directory) and directory.name.endswith("-claude-code-session.jsonl")
    assert (result["status"], result["source"], result["files"]) == ("written", "claude-code", ["trajectory.json", "import.json"])
    assert sorted(path.name for path in directory.iterdir()) == ["import.json", "trajectory.json"]
    assert json.loads((directory / "import.json").read_text()) == {key: value for key, value in result.items() if key != "path"}
    trajectory = (directory / "trajectory.json").read_text()
    assert "alice.zhang" not in trajectory and "/Users/" not in trajectory and "[已脱敏:email#1]" in trajectory and '"~/proj"' in trajectory
    assert result["redaction"]["rules"] == {"email": 1, "path-user": 1}
    # The converter's own field: only the pass after it saw that home directory.
    assert result["redaction"]["after_conversion"] == {"path-user": 1}
    assert result["conversion"] == {"harbor_version": "0.26.0", "steps": 3, "agent": {"name": "claude-code", "version": "1", "model_name": None},
                                    "bad_lines": 0, "dropped": {"queue-operation": 1}, "duplicates": 0, "left_out": {}}
    assert result["input"] == {"bytes": len(jsonl(CLAUDE).encode()), "zstd": False, "lines": 3, "placeholders": {}}
    assert calls(env) == ["claude-code"]


def test_numbering_goes_on_from_the_placeholders_the_file_holds(tmp_path, env):
    ran = run(tmp_path, env, "said [已脱敏:email#1] and [已脱敏:email#2]\nnow carol@corp-mail.test\n", name="notes.log")
    assert ran.code == 0, ran.err
    result = ran.json()
    assert (result["status"], result["source"], result["files"]) == ("unconverted", "text", ["original.redacted.log", "import.json"])
    assert (stored(tmp_path) / "original.redacted.log").read_text() == "said [已脱敏:email#1] and [已脱敏:email#2]\nnow [已脱敏:email#3]\n"
    assert result["input"]["placeholders"] == {"email": 2}
    assert calls(env) == []


@pytest.mark.parametrize(("content", "source"), [
    (jsonl([{"type": "session_meta", "payload": {"id": "t1"}}, {"type": "response_item", "payload": {"type": "message"}}]), "codex"),
    (jsonl([{"type": "session", "version": 4, "id": "s1"}, {"type": "user/message", "data": {}}]), "dsh"),
    (json.dumps({"schema_version": "ATIF-v1.7", "agent": {"name": "x"}, "steps": []}) + "\n", "atif"),
    (json.dumps({"schema_version": "ATIF-v1.7", "agent": {"name": "x"}, "steps": []}, indent=2), "atif"),
    (jsonl([{"type": "something", "payload": 1}, {"type": "user", "message": {}}]), "text"),
    ('{"a": 1}\n{"b": 2}\n', "text"),
])
def test_the_format_comes_from_what_the_file_holds(tmp_path, env, content, source):
    ran = run(tmp_path, env, content, name="upload.bin")
    assert ran.code == 0, ran.err
    assert ran.json()["source"] == source
    assert calls(env) == ([] if source == "text" else [source])


def test_a_file_that_is_not_valid_atif_is_kept_redacted_and_says_why(tmp_path, env):
    ran = run(tmp_path, env, json.dumps({"schema_version": "ATIF-v1.7", "steps": [], "note": "bob@corp-mail.test"}), name="t.json")
    assert ran.code == 0, ran.err
    result = ran.json()
    assert (result["status"], result["source"], result["error"]) == ("unconverted", "atif", {"code": "atif_invalid", "message": "agent: Field required"})
    assert "[已脱敏:email#1]" in (stored(tmp_path) / "original.redacted.json").read_text()


def test_lines_the_converter_could_not_read_make_it_degraded(tmp_path, env):
    ran = run(tmp_path, env, jsonl(CLAUDE) + "BADLINE {\n")
    assert ran.code == 0, ran.err
    assert (ran.json()["status"], ran.json()["conversion"]["bad_lines"]) == ("degraded", 1)


@pytest.mark.parametrize(("content", "code", "exit_code"), [
    (jsonl(CLAUDE) + "NOCONVERT\n", "trajectory_conversion_failed", 2),
    (jsonl(CLAUDE) + "CRASH\n", "trajectory_converter_failed", 70),
    (jsonl(CLAUDE) + "BADSHAPE\n", "trajectory_converter_failed", 70),
    (jsonl(CLAUDE) + "NOFILE\n", "trajectory_converter_failed", 70),
    (b"ok\n\xff\xfe\n", "trajectory_not_text", 2),
    (b"\x28\xb5\x2f\xfd not zstd", "trajectory_zstd_invalid", 2),
    ("\n  \n", "trajectory_empty", 2),
])
def test_a_failure_stores_nothing_and_says_why(tmp_path, env, content, code, exit_code):
    ran = run(tmp_path, env, content)
    assert ran.code == exit_code, ran.err
    assert ran.error()["code"] == code
    assert list((tmp_path / "out").iterdir()) == []
    if code == "trajectory_conversion_failed":
        assert ran.error()["converter_code"] == "dsh_session_empty"
    # What the converter said is redacted before se shows it.
    assert "carol@" not in ran.err


def test_the_converter_gets_no_key_and_writes_outside_the_trajectories(tmp_path, env):
    ran = run(tmp_path, {**env, "SE_KEY": "se_x", "HOME": str(tmp_path / "home")}, jsonl(CLAUDE))
    assert ran.code == 0, ran.err
    seen = json.loads((Path(env["PATH"]) / "supereval-to-atif.seen").read_text())
    assert "SE_KEY" not in seen["environ"] and "PATH" in seen["environ"]
    assert not seen["output"].startswith(str(tmp_path / "out"))


def test_a_converter_that_cannot_start_is_its_fault_not_the_directory(tmp_path, env):
    (Path(env["PATH"]) / "supereval-to-atif").write_text("#!/nonexistent/python3\n")
    ran = run(tmp_path, env, jsonl(CLAUDE))
    assert (ran.code, ran.error()["code"]) == (70, "trajectory_converter_failed")
    assert list((tmp_path / "out").iterdir()) == []


def test_a_converter_the_system_killed_says_so(tmp_path, env):
    ran = run(tmp_path, env, jsonl(CLAUDE) + "KILLED\n")
    assert (ran.code, ran.error()["code"]) == (70, "trajectory_converter_failed")
    assert "killed by signal 9" in ran.error()["message"]
    assert list((tmp_path / "out").iterdir()) == []


def test_without_the_converter_a_known_format_is_refused_and_text_still_imports(tmp_path):
    # On this computer the converter is not installed: that is where se runs, not a bug in se (70).
    ran = run(tmp_path, {"PATH": str(tmp_path / "nothing")}, jsonl(CLAUDE))
    assert (ran.code, ran.error()["code"]) == (2, "trajectory_converter_missing")
    assert "only available in the cloud" in ran.error()["message"]
    assert list((tmp_path / "out").iterdir()) == []
    text = run(tmp_path, {"PATH": str(tmp_path / "nothing")}, "plain words\n", name="a.txt")
    assert (text.code, text.json()["status"]) == (0, "unconverted")


def test_a_zstd_file_is_read_through_and_named_without_its_suffix(tmp_path, env):
    ran = run(tmp_path, env, zstandard.ZstdCompressor().compress(jsonl(CLAUDE).encode()), name="rollout.jsonl.zst")
    assert ran.code == 0, ran.err
    assert ran.json()["input"]["zstd"] is True
    assert stored(tmp_path).name.endswith("-claude-code-rollout.jsonl")


def test_the_members_choices_and_words_are_applied(tmp_path, env):
    (tmp_path / "choices.json").write_text(json.dumps({"categories": {}, "keep": ["alice.zhang@corp-mail.test"]}))
    ran = run(tmp_path, env, "alice.zhang@corp-mail.test 13812345678 Project Falcon\n", "--choices", "choices.json", "--words", "-", name="a.txt", stdin="Project Falcon\n")
    assert ran.code == 0, ran.err
    assert (stored(tmp_path) / "original.redacted.txt").read_text() == "alice.zhang@corp-mail.test [已脱敏:phone#1] [已脱敏:word#1]\n"
    categories = ran.json()["redaction"]["categories"]
    assert (categories["email"]["kept"], categories["phone"]["found"], categories["word"]["found"]) == (1, 1, 1)
    assert ran.json()["redaction"]["words"] == 1


@pytest.mark.parametrize(("choices", "words", "code"), [
    ('{"categories": {"secret": false}, "keep": []}', None, "redaction_choices_invalid"),
    ("not json", None, "redaction_choices_invalid"),
    (None, "a\n", "redaction_word_too_short"),
])
def test_choices_or_words_that_do_not_hold_are_refused(tmp_path, env, choices, words, code):
    flags = []
    if choices is not None:
        (tmp_path / "choices.json").write_text(choices)
        flags += ["--choices", "choices.json"]
    if words is not None:
        flags += ["--words", "-"]
    ran = run(tmp_path, env, "text\n", *flags, stdin=words or "")
    assert (ran.code, ran.error()["code"]) == (2, code)
    assert not (tmp_path / "out").exists()


def test_a_second_import_of_the_same_name_in_the_same_second_gets_its_own_directory(tmp_path):
    (tmp_path / "a.txt").write_text("x\n")
    request = Request(path=tmp_path / "a.txt", name="a.txt", choices=default_choices(), words=(), short_env_values=0, into=tmp_path / "out", environ={"PATH": ""})
    now = datetime(2026, 12, 8, 7, 30, 12, tzinfo=UTC)
    first, second = (import_trajectory(request, load_rules(), now) for _ in range(2))
    assert [Path(first["path"]).name, Path(second["path"]).name] == ["20261208-073012-text-a.txt", "20261208-073012-text-a.txt-2"]
    assert first["imported_at"] == "2026-12-08T07:30:12Z"


def test_a_person_reads_what_happened(tmp_path, env):
    source = tmp_path / "s.jsonl"
    source.write_text(jsonl(CLAUDE) + "BADLINE\n")
    ran = se(["trajectory", "import", str(source), "--name", "../我的 会话.jsonl"], home=tmp_path / "home", env=env, cwd=tmp_path)
    assert ran.code == 0, ran.err
    directory = next((tmp_path / "home" / "files" / "trajectories").iterdir())
    assert directory.name.endswith("-claude-code-_我的 会话.jsonl")
    assert ran.out.splitlines() == [
        f"Imported {directory}: converted to ATIF, with some records left out (claude-code, 4 steps)",
        "  Lines that could not be parsed: 1",
        "  This pass also removed: path_user 1, email 1",
    ]
    assert os.stat(directory).st_mode & 0o777 == 0o755


def test_the_name_is_redacted_and_keeps_only_a_plain_suffix(tmp_path, env):
    ran = run(tmp_path, env, "x\n", "--name", "from carol@corp-mail.test as.we~ird", name="a.txt")
    assert ran.code == 0, ran.err
    result = ran.json()
    assert result["name"] == "from [已脱敏:email#1] as.we~ird"
    assert stored(tmp_path).name.endswith("-text-from [已脱敏:email#1] as.we~ird")
    assert result["files"] == ["original.redacted", "import.json"]


def test_a_name_with_a_control_character_or_a_turnaround_mark_is_cleaned(tmp_path, env):
    ran = run(tmp_path, env, "x\n", "--name", "a\u202eb\x85c.txt", name="a.txt")
    assert ran.code == 0, ran.err
    assert stored(tmp_path).name.endswith("-text-a_b_c.txt")


def test_choices_and_words_cannot_both_come_from_stdin(tmp_path, env):
    ran = run(tmp_path, env, "x\n", "--choices", "-", "--words", "-", name="a.txt")
    assert (ran.code, ran.error()["code"]) == (2, "invalid_input")


def test_env_values_too_short_to_be_words_are_counted(tmp_path, env):
    ran = run(tmp_path, env, "PORT=8080 and DB_PASSWORD=pa55wrd\n", "--words", "-", name="a.txt", stdin="PORT=8080\nDB_PASSWORD=pa55wrd\n")
    assert ran.code == 0, ran.err
    # The password is a secret's shape first; the words run after every rule.
    assert (stored(tmp_path) / "original.redacted.txt").read_text() == "[已脱敏:word#1] and DB_PASSWORD=[已脱敏:secret#1]\n"
    assert ran.json()["redaction"]["short_env_values"] == 1


def test_a_place_that_cannot_be_written_is_trajectories_unwritable(tmp_path, env):
    (tmp_path / "out").write_text("a file, not a directory")
    ran = run(tmp_path, env, "x\n", name="a.txt")
    assert (ran.code, ran.error()["code"]) == (2, "trajectories_unwritable")


def test_a_long_name_keeps_its_whole_suffix(tmp_path, env):
    ran = run(tmp_path, env, "x\n", "--name", "a" * 117 + ".jsonl", name="a.txt")
    assert ran.code == 0, ran.err
    assert ran.json()["files"] == ["original.redacted.jsonl", "import.json"]

import os

from se_fake import se


def conversation(home, session, title, mtime):
    (home / "conversations" / session).mkdir(parents=True)
    if title is not None:
        state = home / ".superevolve" / "conversations" / session
        state.mkdir(parents=True)
        (state / "title").write_text(title)
        os.utime(state / "title", (mtime, mtime))


def test_the_conversations_are_listed_by_their_last_turn_with_their_titles(tmp_path):
    home = tmp_path / "home"
    conversation(home, "sess_old", "查漏伏笔的题\n", 1_700_000_000)
    conversation(home, "sess_new", "第 2 版评测", 1_800_000_000)
    conversation(home, "sess_untitled", None, 0)
    (home / "conversations" / "notes.md").write_text("not a conversation")
    ran = se(["conversations", "--json"], home=home, env={}, cwd=tmp_path)
    assert ran.code == 0, ran.err
    rows = ran.json()["conversations"]
    assert [row["directory"].rsplit("/", 1)[1] for row in rows] == ["sess_new", "sess_old", "sess_untitled"]
    assert rows[0]["title"] == "第 2 版评测" and rows[0]["last_turn"] == "2027-01-15T08:00:00Z"
    assert rows[2] == {"directory": str((home / "conversations" / "sess_untitled").resolve()), "last_turn": None, "title": None}
    text = se(["conversations"], home=home, env={}, cwd=tmp_path)
    assert text.out.splitlines()[0] == "directory\tlast turn\ttitle"
    assert text.out.splitlines()[3].endswith("\t-\t-")


def test_the_working_directories_are_named_through_their_links(tmp_path):
    home = tmp_path / "home"
    efs = tmp_path / "efs" / "root" / "conversations"
    efs.mkdir(parents=True)
    home.mkdir()
    (home / "conversations").symlink_to(efs)
    (efs / "sess_1").mkdir()
    ran = se(["conversations", "--json"], home=home, env={}, cwd=tmp_path)
    assert ran.json()["conversations"][0]["directory"] == str((efs / "sess_1").resolve())


def test_a_sandbox_with_no_conversation_lists_none(tmp_path):
    ran = se(["conversations", "--json"], home=tmp_path, env={}, cwd=tmp_path)
    assert (ran.code, ran.json()) == (0, {"conversations": []})

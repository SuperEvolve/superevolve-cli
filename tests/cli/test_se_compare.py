"""Local comparisons run without loading an account, contacting a service, or opening a draft."""

import io
import json
import threading

import httpx
import pytest

from superevolve import cli, panel
from superevolve.comparison import snapshot
from superevolve.errors import CliError

ROW = {"original": "same", "before": "first", "after": "second"}


@pytest.mark.parametrize("use_file", [True, False])
def test_compare_is_offline_even_with_an_account_and_auto_updates(tmp_path, monkeypatch, use_file):
    def unexpected(*args, **kwargs):
        pytest.fail("unexpected account, version, telemetry or update call")

    monkeypatch.setattr(cli, "check", unexpected)
    monkeypatch.setattr(cli.telemetry, "report", unexpected)
    monkeypatch.setattr(cli.autoupdate, "start", unexpected)
    monkeypatch.setattr(cli.Context, "settings", property(unexpected))
    pages = []

    def local(home, page, environ, *, skill=None):
        pages.append(page)
        return "http://127.0.0.1:1234/console/panel.html"

    monkeypatch.setattr(panel, "comparison_link", local)
    source = json.dumps({"title": "Review", "columns": ["Name", "Old", "New"], "rows": [
        {**ROW, "context": "office", "group": "Drafts"}, {**ROW, "group": "Runs", "after": "private reply"},
    ]})
    if use_file:
        (tmp_path / "input.json").write_text(source)
    out = io.StringIO()
    code = cli.main(["--json", "compare", "input.json" if use_file else "-"], cwd=tmp_path, home=tmp_path,
                    environ={"SE_CLIENT": "codex", "LC_ALL": "en", "SE_KEY": "unused"}, auto_update=True,
                    stdin=io.StringIO("" if use_file else source), stdout=out)
    result = json.loads(out.getvalue())
    assert code == 0 and result["rows"] == 2 and result["local"]
    assert result["open"]["tool"] == "open_in_codex" and result["open"]["arguments"]["placement"] == "right"
    assert "private reply" not in out.getvalue()
    assert len(json.loads(pages[0])["rows"]) == 2
    assert all(word in pages[0] for word in ("office", "private reply", "Drafts", "Runs", "Name", "Old", "New"))


@pytest.mark.parametrize("bad", [None, [], {"rows": []}, {"rows": [ROW], "columns": ["one"]}, {"rows": [{}]},
                                 {"rows": [{**ROW, "after": None}]}, {"rows": [{**ROW, "group": []}]}])
def test_bad_comparisons_fail_instead_of_dropping_rows(bad):
    with pytest.raises(CliError):
        snapshot(bad)


def test_local_comparison_separates_untrusted_text_from_the_offline_component():
    attack = '</style><script src="https://example.org"></script>'
    page, _ = snapshot({"title": attack, "columns": [attack, "b", "c"], "rows": [{key: attack for key in (*ROW, "context", "group")}]})
    assert json.loads(page)["rows"][0]["after"] == attack
    with panel.Panel({"secret": "local", "comparison": page}, httpx.MockTransport(lambda req: pytest.fail("upstream"))) as server:
        assert server.ready()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with httpx.Client(base_url=f"http://{server.host}", trust_env=False) as client:
                assert client.get(panel.PAGE).status_code == 403
                assert client.get(panel.PAGE, params={"key": "local"}, headers={"host": "elsewhere"}).status_code == 403
                result = client.get(panel.PAGE, params={"key": "local"}, follow_redirects=True)
                assert result.status_code == 200 and result.url.query == b"compare=1"
                assert panel.MARK in result.text and attack not in result.text
                asked = client.get(panel.PAGE, params={"key": "local", "thread": "t&1"}, follow_redirects=True)
                assert dict(asked.url.params) == {"compare": "1", "thread": "t&1"}
                assert "default-src 'none'" in result.headers["content-security-policy"]
                assert "script-src 'self'" in result.headers["content-security-policy"]
                assert client.get(panel.COMPARISON).json() == json.loads(page)
                assert not any("https:" in line for line in result.text.splitlines() if "<link " in line)
                for path in server.assets:
                    assert client.get(path).status_code == 200
                for path in (panel.DRAFT, panel.API + "/v1/eval-runs", "/console/assets/main.js", "/console/evaluations/123"):
                    assert client.get(path).status_code == 404
        finally:
            server.shutdown()


def test_the_link_carries_the_conversation_in_codex_only(tmp_path, monkeypatch):
    monkeypatch.setattr(panel, "_start", lambda state, source, environ: "http://127.0.0.1:1/p?key=k")
    assert panel.comparison_link(tmp_path, "{}", {"CODEX_THREAD_ID": "t1"}) == "http://127.0.0.1:1/p?key=k&thread=t1"
    assert panel.comparison_link(tmp_path, "{}", {}) == "http://127.0.0.1:1/p?key=k"


def test_compare_keeps_distinct_versions_and_can_reopen_without_the_input(tmp_path, monkeypatch):
    from superevolve.comparison import directory, versions

    pages = []
    monkeypatch.setattr(panel, "comparison_link", lambda home, page, environ, *, skill=None: pages.append(page) or "http://127.0.0.1/")
    root = directory(tmp_path)

    def run(*args, answer=""):
        payload = {"title": "Plan", "rows": [{**ROW, "after": answer}], "guidance": "Find evidence"}
        return cli.main(["compare", *args, "--json"], home=tmp_path, environ={"LC_ALL": "en"},
                        stdout=io.StringIO(), stderr=io.StringIO(), stdin=io.StringIO(json.dumps(payload)))

    assert run() != 0
    assert run("-", answer="A") == run("-", answer="B") == 0
    entries = versions(root)
    assert len(entries) == 2
    assert run("-", answer="A") == 0 and versions(root) == entries
    assert run() == 0 and pages[-1] == pages[1]
    assert json.loads(pages[-1])["guidance"] == "Find evidence"
    assert root.stat().st_mode & 0o077 == 0
    assert all(not path.stat().st_mode & 0o077 for path in root.iterdir())


def test_history_requires_a_cookie_and_serves_only_saved_snapshots(tmp_path):
    from superevolve.comparison import attach, identity, save

    first, _ = snapshot({"rows": [ROW]})
    second, _ = snapshot({"rows": [{**ROW, "after": "private reply"}]})
    save(tmp_path, first)
    config = {"archive": str(tmp_path), "comparison": first, "secret": "local"}
    history = panel.COMPARISON + "/history"
    with panel.Panel(config, httpx.MockTransport(lambda req: pytest.fail("upstream"))) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with httpx.Client(base_url=f"http://{server.host}", trust_env=False) as client:
                assert client.get(history).status_code == 403
                assert client.get(panel.COMPARISON, params={"id": identity(first)}).status_code == 403
                client.get(panel.PAGE, params={"key": "local"})
                save(tmp_path, second)
                attach(tmp_path, first, [{"name": "Skill", "content": "private rule"}])
                assert client.get(panel.COMPARISON, params={"id": identity(first)}).json()["artifacts"][0]["content"] == "private rule"
                (tmp_path / ("0" * 64 + ".json")).symlink_to(tmp_path / (identity(second) + ".json"))
                index = client.get(history)
                assert "private rule" not in index.text
                assert index.json()["selected"] == identity(first)
                assert len(index.json()["versions"]) == 2 and "private reply" not in index.text
                for key in ("0" * 64, "../config", "unknown", ""):
                    assert client.get(panel.COMPARISON, params={"id": key}).status_code == 404
                assert client.get(panel.COMPARISON, params={"id": identity(second)}).json() == json.loads(second)
        finally:
            server.shutdown()


def test_comparison_keeps_labels_separate_from_repeated_titles():
    details = {"description": "Select the holdout run.", "tags": ["acceptance"]}
    page, _ = snapshot({"rows": [
        {**ROW, "before_meta": {"description": "First"}, "after_meta": {**details, "unrelated": "private"}},
        {**ROW, "after_meta": {"description": "Second", "tags": ["baseline"]}},
        ROW,
    ]})
    first, second, plain = json.loads(page)["rows"]
    assert first["after"] == second["after"] == plain["after"]
    assert first["after_meta"] == details and second["after_meta"]["tags"] == ["baseline"]
    assert first["before_meta"] == {"description": "First", "tags": []}
    assert "after_meta" not in plain and "before_meta" not in plain


@pytest.mark.parametrize("meta", [None, [], {}, {"description": " "}, {"description": "d", "tags": "x"},
                                  {"description": "d", "tags": [None]}])
def test_comparison_rejects_invalid_metadata(meta):
    with pytest.raises(CliError):
        snapshot({"rows": [{**ROW, "after_meta": meta}]})


def test_compare_attaches_only_the_version_artifacts_without_rewriting_history(tmp_path, monkeypatch):
    from superevolve.comparison import directory, read, versions, with_artifacts

    root = directory(tmp_path)
    monkeypatch.setattr(panel, "comparison_link", lambda *_, **kwargs: "http://127.0.0.1/")
    rule = {"name": "命名规则", "content": "## Rules"}
    result = {"name": "命名清单 · 22 项", "content": "| name |"}

    def run(**extra):
        return cli.main(["compare", "-", "--json"], home=tmp_path, environ={"LC_ALL": "en"},
                        stdin=io.StringIO(json.dumps({"rows": [ROW], **extra})), stdout=io.StringIO(), stderr=io.StringIO())

    assert run() == 0
    history = versions(root)
    page = read(root, history[0]["id"])
    legacy = root / "sources"
    legacy.mkdir(mode=0o700)
    (legacy / (history[0]["id"] + ".json")).write_text('{"request": "private"}')
    assert with_artifacts(root, page) == page
    for _ in range(2):
        assert run(artifacts=[{**rule, "extra": "private"}, result], pairs=[{}], request="private") == 0
    assert run(artifacts=[result]) != 0
    assert versions(root) == history
    data = json.loads(with_artifacts(root, page))
    assert data == {**json.loads(page), "artifacts": [rule, result]}
    assert all(not path.stat().st_mode & 0o077 for path in (root / "artifacts").rglob("*"))


@pytest.mark.parametrize("invalid", [None, [], "file", [None], [{}], [{"name": "../secret", "content": "a"}],
                                    [{"name": "X", "content": ""}], [{"name": "Y", "content": "a"}] * 2])
def test_reject_invalid_or_ambiguous_artifacts(invalid):
    from superevolve.comparison import artifacts

    with pytest.raises(CliError):
        artifacts({"artifacts": invalid})


def test_local_comparison_can_read_global_skills_only_in_its_authenticated_panel(tmp_path, monkeypatch):
    home = tmp_path / "home"
    (home / ".codex").mkdir(parents=True)
    for scope in (home, tmp_path / "project"):
        skill = scope / ".agents/skills" / scope.name
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(f"---\nname: {scope.name}\ndescription: example\n---\n# {scope.name} rule\n")
    monkeypatch.setattr(panel.Path, "home", lambda: home)
    monkeypatch.delenv("CODEX_HOME", raising=False)
    monkeypatch.chdir(tmp_path / "project")
    page, _ = snapshot({"rows": [ROW]})
    with panel.Panel({"secret": "local", "comparison": page}, httpx.MockTransport(lambda req: pytest.fail("upstream"))) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with httpx.Client(base_url=f"http://{server.host}", trust_env=False) as client:
                detail = panel.SKILLS + "/text"
                for url in (panel.SKILLS, detail):
                    assert client.get(url).status_code == 403
                client.get(panel.PAGE, params={"key": "local"})
                assert client.get(panel.PAGE, params={"compare": "1", "skills": "1"}).status_code == 200
                agents = {a["kind"]: a["skills"] for a in client.get(panel.SKILLS).json()["agents"]}
                assert [s["name"] for s in agents["codex"]] == ["home"]
                assert "# home rule" in client.get(detail, params={"kind": "codex", "name": "home"}).json()["text"]
                for name in ("project", "../../../secret"):
                    assert client.get(detail, params={"kind": "codex", "name": name}).status_code == 404
                assert client.get(panel.COMPARISON).json() == json.loads(page)
        finally:
            server.shutdown()


def test_pairs_share_the_same_local_skill_history_and_reject_incomplete_answers(tmp_path, monkeypatch):
    from superevolve.comparison import directory, read, versions

    opened = []
    def local(home, page, environ, *, skill=None):
        opened.append((page, skill))
        return "http://127.0.0.1:1234/"

    def run(*args):
        return cli.main(["compare", *args, "--json"], home=tmp_path, cwd=tmp_path, environ={}, stdout=io.StringIO(), stderr=io.StringIO())

    monkeypatch.setattr(panel, "comparison_link", local)
    a = {"question": "q", "reply": "original", "complete": True, "stop_reason": "end_turn"}
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "one.json").write_text(json.dumps(a))
    args = ["a", "b", "--title", "review", "--skill", "src:one", "--skill", "two", "--change", "what changed"]
    for invalid in ({"question": "unrelated"}, {"complete": False}, {"stop_reason": "cancelled"}):
        (tmp_path / "b/one.json").write_text(json.dumps(a | invalid))
        assert run(*args) == 2
    assert not opened
    (tmp_path / "b/one.json").write_text(json.dumps(a | {"reply": "new"}))
    assert run(*args) == run(*args) == 0
    root = directory(tmp_path)
    record, = versions(root)
    assert record["skills"] == ["src:one", "two"] and record["change"] == "what changed"
    page = read(root, record["id"])
    row, = json.loads(page)["rows"]
    assert (row["original"], row["before"], row["after"]) == ("q", "original", "new")
    assert run("--skill", "src:one") == 0 and opened[-1] == ("", "src:one")
    assert run("--skill", "../not-a-skill") == 2
    assert run("a", "b", "--title", "review", "--skill", "other") == 2
    assert versions(root) == [record]


def test_associating_an_old_snapshot_keeps_its_content_order_and_artifacts(tmp_path):
    from superevolve.comparison import (
        association,
        attach,
        identity,
        read,
        relate,
        save,
        versions,
        with_artifacts,
    )

    page, _ = snapshot({"rows": [ROW]})
    save(tmp_path, page)
    attach(tmp_path, page, [{"name": "rule", "content": "original"}])
    original = versions(tmp_path)[0]
    assert snapshot(json.loads(page))[0] == page
    relate(tmp_path, page, association(["one"], "changed label"))
    assert versions(tmp_path) == [{**original, "skills": ["one"], "change": "changed label"}]
    assert read(tmp_path, identity(page)) == page
    assert json.loads(with_artifacts(tmp_path, page))["artifacts"][0]["content"] == "original"


def test_answers_need_no_more_than_the_question_the_reply_and_complete(tmp_path):
    from superevolve.comparison import pair_answers
    from superevolve.errors import CliError
    for side, row in (("a", {"complete": True}), ("b", {"complete": True}), ("c", {"complete": True, "stop_reason": "max_tokens"})):
        (tmp_path / side).mkdir()
        (tmp_path / side / "q.json").write_text(json.dumps({"question": "写开头", "reply": side, **row}))
    assert pair_answers(tmp_path / "a", tmp_path / "b", None, None)["rows"] == [{"original": "写开头", "before": "a", "after": "b", "context": "q"}]
    with pytest.raises(CliError):
        pair_answers(tmp_path / "a", tmp_path / "c", None, None)

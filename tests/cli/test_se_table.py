"""Local comparisons run without loading an account, contacting a service, or opening a draft."""

import io
import json
import threading

import httpx
import pytest
from table_service import Workspace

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
    code = cli.main(["--json", "eval", "table", "input.json" if use_file else "-"], cwd=tmp_path, home=tmp_path,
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
                for path in ("/api/draft", "/api/eval/v1/eval-runs", "/console/assets/main.js", "/console/evaluations/123"):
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
        return cli.main(["eval", "table", *args, "--json"], home=tmp_path, environ={"LC_ALL": "en"},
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
        return cli.main(["eval", "table", "-", "--json"], home=tmp_path, environ={"LC_ALL": "en"},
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
        return cli.main(["eval", "table", *args, "--json"], home=tmp_path, cwd=tmp_path, environ={}, stdout=io.StringIO(), stderr=io.StringIO())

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


def test_one_rule_many_runs_and_one_run_in_several_views(tmp_path):
    from superevolve.comparison import save, versions

    a, b, c = [{"id": key, "rule": 9} for key in "abc"]
    first = snapshot({"rows": [ROW], "runs": [a, b]})[0]
    second = snapshot({"rows": [ROW], "runs": [c, b]})[0]
    for page in [first, second, first]:
        save(tmp_path, page)
    entries = versions(tmp_path)
    assert len(entries) == 2
    assert {run["id"] for e in entries for run in e["runs"]} == {"a", "b", "c"}
    assert {run["rule"] for e in entries for run in e["runs"]} == {9}
    for other in [dict(b, rule=10), b]:
        bad = snapshot({"rows": [dict(ROW, after="changed" if other == b else ROW["after"])], "runs": [a, other]})[0]
        with pytest.raises(CliError):
            save(tmp_path, bad)
    assert versions(tmp_path) == entries


def test_attaching_old_records_preserves_original_page_saved_time_and_artifacts(tmp_path):
    from superevolve.comparison import (
        attach,
        identity,
        link_records,
        read,
        save,
        versions,
        with_artifacts,
    )

    page = snapshot({"rows": [ROW], "columns": ["q", "V7", "V8"]})[0]
    save(tmp_path, page)
    attach(tmp_path, page, [{"name": "notes", "content": "notes"}])
    previous, = versions(tmp_path)
    assert "runs" not in previous
    fields = {"runs": [{"id": "old"}, {"id": "new", "rule": 8, "review": "pending"}], "case_ids": ["a"]}
    for _ in range(2):
        link_records(tmp_path, page, fields)
    linked, = versions(tmp_path)
    assert read(tmp_path, identity(page)) == page
    assert linked["saved"] == previous["saved"]
    assert linked["runs"][1]["rule"] == 8
    loaded = json.loads(with_artifacts(tmp_path, page))
    assert loaded["artifacts"][0]["content"] == "notes"
    assert loaded["case_ids"] == ["a"]
    with pytest.raises(CliError):
        link_records(tmp_path, page, {**fields, "runs": [{"id": "x"}, {"id": "y"}]})


@pytest.mark.parametrize("fields", [{"runs": []}, {"runs": [{"id": "a"}, {"id": "a"}]},
                                   {"runs": [{"id": "a"}, {"id": "b", "rule": True}]},
                                   {"case_ids": []}, {"case_ids": ["a", "a"]}])
def test_invalid_provenance(fields):
    with pytest.raises(CliError):
        snapshot({"rows": [ROW, ROW], **fields})


def test_task_keeps_history_scopes_and_opens_results_first(tmp_path, monkeypatch):
    from superevolve.comparison import directory, versions
    pages = []
    monkeypatch.setattr(panel, "comparison_link", lambda home, page, environ, **kw: pages.append(page) or "http://127.0.0.1:1234/console/panel.html")
    def invoke(*args, value=None, success=True):
        out = io.StringIO()
        status = cli.main(["eval", "table", "--task", "my-task", "--json", *args], cwd=tmp_path, home=tmp_path,
                          environ={"SE_CLIENT": "codex", "LC_ALL": "en"}, stdin=io.StringIO(json.dumps(value)),
                          stdout=out, stderr=io.StringIO())
        assert (status == 0) == success
        if success:
            assert json.loads(out.getvalue())["title"] == "One"
    invoke(success=False)
    invoke("-", "--title", "One", value={"title": "First", "rows": [ROW]})
    first = pages[-1]
    invoke("-", "--scope", "validation", value={"title": "Next", "rows": [ROW]})
    invoke("-", "--scope", "audit", value={"title": "Check", "rows": [ROW]})
    invoke()
    assert pages[-1] == first
    views = versions(directory(tmp_path))
    assert len(views) == 3 and {v["title"] for v in views} == {"One"}
    assert {v["scope"] for v in views} == {"main", "validation", "audit"}
    invoke("--scope", "audit", success=False)
    invoke("--task", "../bad", success=False)


def test_curated_view_verifies_sources_and_preserves_old_links(tmp_path):
    from superevolve.comparison import identity, read, save, versions, with_artifacts
    from superevolve.comparison_tasks import link_task
    data = {"title": "First", "rows": [ROW], "runs": [{"id": "a"}, {"id": "b"}], "case_ids": ["one"]}
    page, _ = snapshot(data)
    save(tmp_path, page)
    key = identity(page)
    link_task(tmp_path, page, "task", "One")
    other, _ = snapshot({"title": "Review", "rows": [{**ROW, "group": "flagged"}]})
    save(tmp_path, other)
    with pytest.raises(CliError):
        link_task(tmp_path, other, "task", "One", references=(["one"], [(key, 1), (key, 0)]))
    link_task(tmp_path, other, "task", "One", references=(["one"], [(key, 0), (key, 1)]))
    assert read(tmp_path, key) == page
    assert json.loads(with_artifacts(tmp_path, other))["title"] == "One"
    assert [r["id"] for r in next(v for v in versions(tmp_path) if v.get("derived"))["runs"]] == ["a", "b"]
    with pytest.raises(CliError):
        save(tmp_path, snapshot({**data, "title": "Changed", "rows": [{**ROW, "before": "fake"}]})[0], task="task")


def test_table_matches_case_and_input_across_batches_without_counting_audit(tmp_path):
    from superevolve.comparison import save, versions
    from superevolve.comparison_tasks import link_task
    def add(ids, rows, scope):
        page, _ = snapshot({"case_ids": ids, "rows": rows})
        save(tmp_path, page)
        link_task(tmp_path, page, "example", "Shared", scope)

    add(["first", "second"], [ROW, {**ROW, "original": "second"}], "main")
    add(["second", "new"], [{**ROW, "original": "second", "group": "run"}, ROW], "validation")
    add(["first"], [{**ROW, "original": "changed"}], "validation")
    add(["extra"], [ROW], "audit")
    views = versions(tmp_path)
    assert {v["table_count"] for v in views} == {4}
    assert all("case_keys" not in v for v in views if v["scope"] == "audit")
    assert len({key for v in views for key in v.get("case_keys", [])}) == 4


def test_a_reply_is_rated_in_the_page_and_read_by_the_same_command(tmp_path, monkeypatch):
    from superevolve.comparison import directory, identity, read, save
    from superevolve.comparison_tasks import link_task
    root = directory(tmp_path)
    page, _ = snapshot({"rows": [ROW, {**ROW, "original": "second"}]})
    save(root, page)
    link_task(root, page, "one", "One")
    key = identity(page)
    with panel.Panel({"secret": "local", "comparison": page, "archive": str(root)}, httpx.MockTransport(lambda req: pytest.fail("upstream"))) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            own = {"origin": f"http://{server.host}"}
            good = {"id": key, "row": 2, "side": "after", "value": "good"}
            with httpx.Client(base_url=f"http://{server.host}", trust_env=False) as client:
                assert client.post(panel.RATINGS, json=good, headers=own).status_code == 403
                client.get(panel.PAGE, params={"key": "local"})
                for origin in ({}, {"origin": "https://example.org"}):
                    assert client.post(panel.RATINGS, json=good, headers=origin).status_code == 403
                assert client.post(panel.COMPARISON, json=good, headers=own).status_code == 404
                for wrong in ({"row": 3}, {"row": 0}, {"row": True}, {"side": "x"}, {"value": "great"}, {"id": "../config"}, {"id": "0" * 64}, {"id": 1}):
                    assert client.post(panel.RATINGS, json={**good, **wrong}, headers=own).status_code == 400
                assert client.post(panel.RATINGS, content=b"x" * 2000, headers=own).status_code == 400
                assert client.post(panel.RATINGS, json=good, headers=own).json() == {"2.after": "good"}
                client.post(panel.RATINGS, json={**good, "row": 1, "side": "before", "value": "bad"}, headers=own)
                client.post(panel.RATINGS, json={**good, "value": "fair"}, headers=own)
                assert client.get(panel.RATINGS, params={"id": key}).json() == {"1.before": "bad", "2.after": "fair"}
        finally:
            server.shutdown()
    monkeypatch.setattr(panel, "comparison_link", lambda *a, **kw: "http://127.0.0.1:1234/console/panel.html")

    def asked():
        out = io.StringIO()
        assert cli.main(["eval", "table", "--task", "one", "--json"], home=tmp_path, cwd=tmp_path, environ={"LC_ALL": "en"}, stdout=out) == 0
        return json.loads(out.getvalue())

    assert {(i["original"], i["reply"], i["rating"]) for i in asked()["ratings"]} == {(ROW["original"], ROW["before"], "bad"), ("second", ROW["after"], "fair")}
    later, _ = snapshot({"rows": [{"original": "second", "before": ROW["after"], "after": "newer"}]})
    save(root, later)
    link_task(root, later, "one", "One")
    from superevolve.comparison_ratings import ratings
    assert ratings(root, identity(later)) == {"1.before": "fair"}  # The same reply, now on the left.
    from superevolve.comparison_ratings import rate
    rate(root, key, 1, "before", None)
    rate(root, key, 2, "after", None)
    assert "ratings" not in asked()
    assert read(root, key) == page


def test_each_row_asks_for_criteria_as_a_whole_question():
    from superevolve.comparison_rubrics import questions

    plan = {
        "tasks": ["same questions", "hold back examples"], "originals": [["table", "one"], ["table", "two"]], "choice": "overall left",
        "questions": [{"rows": [1], "expectation": "a draft"}, {"rows": [2]}],
        "preferences": [{"state": "draft", "criterion": "guess", "rows": [1, 2]},
                        {"state": "confirmed", "criterion": "show the difference", "rows": [1]}],
    }
    first, second = questions(plan, [ROW] * 2, {"1.before": "bad"})
    assert first["question"] == "table\n\none" and first["preferences"] == ["show the difference"]
    assert first["answers"][0]["rating"] == "bad" and "rating" not in first["answers"][1]
    assert set(second) == {"question", "answers"}  # Neither another row, a draft nor an overall choice is told.


def test_deepseek_criteria_concurrency_explicit_and_default():
    import asyncio

    from superevolve.comparison_rubrics import generate

    async def peak(model):
        active = highest = 0

        async def service(request):
            nonlocal active, highest
            if request.method == "GET":
                assert request.url.path == "/v1/models" and model is None
                return httpx.Response(200, json={"models": [{"id": "ark/deepseek-flash", "is_default": True}]})
            active += 1
            highest = max(active, highest)
            await asyncio.sleep(0)
            active -= 1
            return httpx.Response(200, json={"state": "done"})

        place = {"eval": "https://eval.test", "key": "secret", "workspace": ""}
        count, *_ = await generate(place, "names", {str(n): {} for n in range(35)}, model=model, transport=httpx.MockTransport(service))
        assert count["done"] == 35
        return highest

    assert asyncio.run(peak("ark/DeepSeek-flash")) == asyncio.run(peak(None)) == 30
    assert asyncio.run(peak("other")) == 4


def test_supereval_writes_the_criteria_question_by_question(tmp_path, monkeypatch):
    import asyncio

    from superevolve.comparison import directory, identity, save, versions
    from superevolve.comparison_ratings import rate, ratings
    from superevolve.comparison_rubrics import generate, questions
    from superevolve.comparison_tasks import link_task
    root, place = directory(tmp_path), {"eval": "https://eval.test", "key": "secret", "workspace": ""}
    page, _ = snapshot({"rows": [ROW, {**ROW, "original": "second"}, {**ROW, "original": "third"}]})
    save(root, page)
    link_task(root, page, "one", "One")
    rate(root, identity(page), 1, "before", "bad")
    keys = versions(root)[0]["case_keys"]
    asked = questions({"goal": "clear names", "preferences": [{"rows": [2], "criterion": "say who picks", "state": "confirmed"}]}, json.loads(page)["rows"], ratings(root, identity(page)))
    assert asked[0]["answers"][0]["text"] == ROW["before"] and asked[0]["answers"][0]["rating"] == "bad" and "rating" not in asked[0]["answers"][1]
    assert asked[1]["preferences"] == ["say who picks"] and "preferences" not in asked[0] and asked[0]["goal"] == "clear names"
    three, sent, kept = ["a", "b", "c"], [], {}

    def service(request):
        assert request.headers["authorization"] == "Bearer secret" and request.url.host == "eval.test"
        if request.method == "GET":
            return httpx.Response(200, json={"criteria": list(kept.values()) if request.url.params["task_id"] == "one" else []})
        body, key = json.loads(request.content), request.url.path.rsplit("/", 1)[1]
        sent.append(body)
        if body["question"] == "third" or len(sent) == 1:
            return httpx.Response(503, json={"error": {"code": "gateway_unavailable", "message": "the model did not answer"}})
        kept[key] = {"question_id": key, "state": "done", "criteria": three, "model": "m"}
        return httpx.Response(200, json=kept[key])

    async def nap(_seconds):
        return None

    monkeypatch.setattr("superevolve.comparison_rubrics.asyncio.sleep", nap)

    def run(answer=service, model=None):
        return asyncio.run(generate(place, "one", dict(zip(keys, asked, strict=True)), model=model, transport=httpx.MockTransport(answer)))

    assert run() == ({"done": 2, "writing": 0, "stalled": 1}, "the model did not answer", "gateway_unavailable")
    assert all(body["task_id"] == "one" and "model" not in body for body in sent)
    sent.clear()
    monkeypatch.setattr("superevolve.comparison_rubrics.AT_ONCE", 1)
    refused = httpx.Response(402, json={"error": {"code": "insufficient_credits", "message": "no credits"}})
    assert run(lambda request: (sent.append(json.loads(request.content)), refused)[1], "m") == ({"done": 0, "writing": 0, "stalled": 3}, "no credits", "insufficient_credits")
    assert [body["model"] for body in sent] == ["m"]  # The rest would be refused alike.

    for more in (["one"], ["other"], []):  # Not signed in, or no table.
        assert cli.main(["benchmark", "criteria", *more, "--json"], home=tmp_path, cwd=tmp_path, environ={"LC_ALL": "en"},
                        stdout=io.StringIO(), stderr=io.StringIO()) != 0

    kept[keys[2]] = {"question_id": keys[2], "state": "failed", "model": "m"}
    for account, transport in ((place, service), ({}, lambda req: pytest.fail("upstream"))):
        with panel.Panel({"secret": "local", "comparison": page, "archive": str(root), **account}, httpx.MockTransport(transport)) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with httpx.Client(base_url=f"http://{server.host}", trust_env=False) as client:
                    assert client.get(panel.RUBRICS, params={"task": "one"}).status_code == 403
                    client.get(panel.PAGE, params={"key": "local"})
                    shown = client.get(panel.RUBRICS, params={"task": "one"}).json()
                    assert shown == ({keys[0]: {"state": "done", "criteria": three}, keys[1]: {"state": "done", "criteria": three}, keys[2]: {"state": "stalled"}} if account else {})
            finally:
                server.shutdown()


def test_the_page_has_the_criteria_written(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    from superevolve.comparison import directory, identity, save, versions
    from superevolve.comparison_answers import Answers, mark
    from superevolve.comparison_tasks import link_task
    from superevolve.comparison_workflow import save_workflow
    root, seen, gate, begun = directory(tmp_path), [], threading.Event(), threading.Event()
    page, _ = snapshot({"rows": [ROW, {**ROW, "original": "second"}]})
    save(root, page)
    link_task(root, page, "one", "One")
    save_workflow(root, "one", {"source": identity(page), "roles": ["answer", "current"], "goal": "clear names"}, versions(root))
    keys = Answers(root, "one").keys
    for key in keys:
        assert mark(root, "one", key, Answers(root, "one").first[key], value="good")

    async def generate(place, task, questions, **_):
        seen.append((place["key"], task, list(questions)))
        begun.set()
        gate.wait(10)
        return {"done": 1, "writing": 0, "stalled": 1}, "no credits", "insufficient_credits"

    monkeypatch.setattr("superevolve.comparison_rubrics.generate", generate)
    account = {"eval": "https://eval.test", "key": "secret", "workspace": ""}
    for place in ({}, account):
        with panel.Panel({"secret": "local", "comparison": page, "archive": str(root), **place}) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with httpx.Client(base_url=f"http://{server.host}", trust_env=False) as client:
                    def ask(task="one", origin=None):
                        return client.post(panel.RUBRICS, json={"task": task}, headers={"origin": origin or f"http://{server.host}"})
                    assert ask().status_code == 403
                    client.get(panel.PAGE, params={"key": "local"})
                    assert ask(origin="https://elsewhere.test").status_code == 403 and ask("other").status_code == 404
                    if not place:
                        assert ask().status_code == 401 and not seen
                        continue
                    with ThreadPoolExecutor(1) as pool:
                        first = pool.submit(ask)
                        assert begun.wait(10) and ask().status_code == 409
                        gate.set()
                    assert first.result().json() == {"done": 1, "writing": 0, "stalled": 1, "code": "insufficient_credits"}
            finally:
                server.shutdown()
    written, held = seen
    assert written == ("secret", "one", keys)
    assert [path.split("/")[:2] for path in held[2]] == [[key, "check"] for key in keys]  # At once against the standard answers.


def test_supereval_scores_the_answers_of_one_side(tmp_path, monkeypatch):
    from superevolve.comparison import directory, identity, save, versions
    from superevolve.comparison_scores import answers
    from superevolve.comparison_tasks import link_task
    from superevolve.comparison_workflow import save_workflow
    root, kept = directory(tmp_path), {}
    page, _ = snapshot({"rows": [ROW, {**ROW, "original": "second", "after": "another"}]})
    save(root, page)
    link_task(root, page, "one", "One")
    save_workflow(root, "one", {"source": identity(page), "roles": ["answer", "current"], "goal": "clear names"}, versions(root))
    keys, of = versions(root)[0]["case_keys"], identity(page)
    left, right = answers(root, "one", of, "before"), answers(root, "one", of, "after")
    assert [path.split("/")[0] for path in right] == keys and not set(left) & set(right)
    body = list(right.values())[1]
    assert body["answer"]["text"] == "another" and body["goal"] == "clear names" and set(body) == {"question", "goal", "answer"}
    assert answers(root, "one", of, "original") is None and answers(root, "one", "0" * 64, "after") is None and answers(root, "other", of, "after") is None

    def service(request):
        if request.method == "GET":
            assert request.url.path == "/v1/criteria/scores" and request.url.params["task_id"] == "one"
            return httpx.Response(200, json={"scores": list(kept.values())})
        question, _, answer = request.url.path.removeprefix("/v1/criteria/").split("/")
        kept[answer] = {"question_id": question, "answer_id": answer, "state": "done", "score": 70, "scores": [{"criterion": "a", "score": 70, "reason": "b"}]}
        return httpx.Response(200, json=kept[answer])

    client = httpx.AsyncClient
    monkeypatch.setattr("superevolve.comparison_rubrics.httpx.AsyncClient", lambda **more: client(**{**more, "transport": httpx.MockTransport(service)}))
    wanted = {"task": "one", "id": of, "side": "after"}
    with panel.Panel({"secret": "local", "comparison": page, "archive": str(root), "eval": "https://eval.test", "key": "secret", "workspace": ""}, httpx.MockTransport(service)) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with httpx.Client(base_url=f"http://{server.host}", trust_env=False, headers={"origin": f"http://{server.host}"}) as browser:
                assert browser.get(panel.SCORES, params=wanted).status_code == 403
                browser.get(panel.PAGE, params={"key": "local"})
                assert browser.get(panel.SCORES, params=wanted).json() == {}
                assert browser.post(panel.SCORES, json={**wanted, "side": "original"}).status_code == 404
                assert browser.post(panel.SCORES, json=wanted).json() == {"done": 2, "writing": 0, "stalled": 0}
                shown = browser.get(panel.SCORES, params=wanted).json()
                assert list(shown) == keys and shown[keys[0]] == {"state": "done", "answer": next(iter(right)).split("/")[-1], "score": 70, "scores": [{"criterion": "a", "score": 70, "reason": "b"}]}
                assert browser.get(panel.SCORES, params={**wanted, "side": "before"}).json() == {}  # Another answer, not scored.
                assert browser.get(panel.SCORES, params={"task": "one", "side": "history"}).json() == {path.replace("/scores/", "/"): 70 for path in right}
        finally:
            server.shutdown()
    for more in (["one"], []):  # Not signed in, or no table named.
        assert cli.main(["eval", "score", *more, "--json"], home=tmp_path, cwd=tmp_path, environ={"LC_ALL": "en"}, stdout=io.StringIO(), stderr=io.StringIO()) != 0

    def bare(request):
        return httpx.Response(200, json={"criteria": [], "scores": []}) if request.method == "GET" else httpx.Response(400, json={"error": {"code": "invalid_request", "message": "write them first"}})
    plain, said = httpx.Client, io.StringIO()
    monkeypatch.setattr("superevolve.comparison_rubrics.httpx.AsyncClient", lambda **more: client(**{**more, "transport": httpx.MockTransport(bare)}))
    monkeypatch.setattr("superevolve.commands.table.httpx.Client", lambda **more: plain(**{**more, "transport": httpx.MockTransport(bare)}))
    monkeypatch.setattr("superevolve.side_panel.open_comparison", lambda *_a, **_k: None)
    assert cli.main(["eval", "score", "one", "--json"], home=tmp_path, cwd=tmp_path, environ={"LC_ALL": "en", "SE_API": "https://x.test", "SE_KEY": "ACCOUNT-KEY", "SE_EVAL_API": "https://eval.test"}, stdout=io.StringIO(), stderr=said) == 2
    assert "se benchmark criteria one" in said.getvalue()


def test_each_question_keeps_its_good_answer_and_has_a_bad_one_replaced(tmp_path, monkeypatch):
    from superevolve.comparison import directory, identity, save, versions
    from superevolve.comparison_answers import Answers, mark, replace, sync
    from superevolve.comparison_ratings import rate, rated
    from superevolve.comparison_scores import answers as scored
    from superevolve.comparison_scores import standing as held
    from superevolve.comparison_store import bring_together
    from superevolve.comparison_tasks import link_task
    from superevolve.comparison_workflow import save_workflow
    clock = iter(f"2026-01-01T00:00:{n:02d}.000Z" for n in range(60))
    monkeypatch.setattr("superevolve.comparison_ratings.now", lambda: next(clock))
    monkeypatch.setattr("superevolve.comparison_answers.now", lambda: next(clock))
    root, other, tables, written, asked = directory(tmp_path), directory(tmp_path / "other"), Workspace(), {}, []
    first = {"original": "first", "before": "old", "after": "older"}
    second = {"original": "second", "before": "old two", "after": "older two"}
    older, _ = snapshot({"columns": ["q", "V1", "V0"], "rows": [first, second]})
    page, _ = snapshot({"columns": ["q", "V2", "actual"], "rows": [{**first, "before": "new", "after": "actual"}, {**second, "before": "new two", "after": "actual two"}]})
    for place in (root, other):
        for one in (older, page):
            save(place, one)
            link_task(place, one, "one", "One")
        save_workflow(place, "one", {"source": identity(page), "roles": ["answer", "current"], "columns": ["V2", "actual"], "goal": "clear"}, versions(place))
    one, two = Answers(root, "one").keys

    def standing(place=root):
        shown = Answers(place, "one").shown()
        return [next(a["text"] for a in shown[key]["history"] if a["id"] == shown[key]["current"]) for key in (one, two)]

    def ident(key, text):
        return next(a["id"] for a in Answers(root, "one").shown()[key]["history"] if a["text"] == text)

    def service(request):
        if request.url.path.startswith("/v1/tables/"):
            return tables(request)
        path = request.url.path.removeprefix("/v1/answers").strip("/").split("/")
        if request.method == "GET":
            return httpx.Response(200, json={"answers": list(written.values())})
        body = json.loads(request.content)
        assert path[-1] == "replacement"
        asked.append(body)
        if len(asked) == 1:
            return httpx.Response(402, json={"error": {"code": "insufficient_credits", "message": "no"}})
        written[path[1]] = {"question_id": path[0], "replaces": path[1], "state": "done", "answer": {"text": f"written {len(asked)}"}, "model": "m", "updated_at": "2026-01-01T00:01:00.000Z"}
        return httpx.Response(200, json=written[path[1]])

    place = {"eval": "https://eval.test", "key": "secret", "workspace": ""}
    client = httpx.Client(transport=httpx.MockTransport(service))
    assert standing() == ["new", "new two"] and [a["text"] for a in Answers(root, "one").shown()[one]["history"]].count("new") == 1
    assert rate(root, identity(older), 1, "after", "good")  # Good in an older version: the new one does not cover it.
    assert standing() == ["older", "new two"]
    assert rate(root, identity(page), 1, "after", "good") and standing()[0] == "older"  # Both good: it stays.
    assert mark(root, "one", one, ident(one, "older"), value="bad") and standing()[0] == "actual"  # Never back to a bad one.
    assert rate(root, identity(page), 2, "after", "bad") and standing()[1] == "new two"  # The actual one being bad changes nothing.
    assert [Answers(root, "one").shown()[key]["if_bad"] for key in (one, two)] == ["rewrite", "rewrite"]
    assert mark(root, "one", two, ident(two, "new two"), value="bad", reason=" too long ") and Answers(root, "one").shown()[two]["state"] == "missing"
    assert mark(root, "one", one, ident(one, "actual"), value="fair") and standing()[0] == "actual"  # Only a bad one is replaced.
    assert mark(root, "one", one, ident(one, "actual"), value="good")
    assert {"rating": "bad", "original": "second", "reply": "new two", "reason": "too long"} in rated(root, "one")
    assert replace(root, "one", two, place, client) == (False, "insufficient_credits") and standing()[1] == "new two"
    assert replace(root, "one", two, place, client) == (True, None) and standing()[1] == "written 2"
    assert asked[1]["rejected"] == [{"text": "actual two"}, {"text": "new two", "reason": "too long"}] and asked[1]["liked"] == [{"question": "first", "answer": {"text": "actual"}}]
    assert replace(root, "one", two, place, client) == (True, None) and len(asked) == 2
    judged = scored(root, "one", identity(page), "before")
    assert [body["answer"]["text"] for body in judged.values()] == ["actual", "written 2"]
    assert all("/check/" in path for path in judged) and held(root, "one") == judged  # The criteria are held to the standard answers,
    assert all("/scores/" in path for path in scored(root, "one", identity(page), "after"))
    assert mark(root, "one", two, ident(two, "written 2"), value="bad")
    assert list(held(root, "one")) == [next(iter(judged))]  # but not to one the person turned down.
    assert mark(root, "one", two, ident(two, "written 2"), value="good")
    assert {"rating": "good", "original": "second", "reply": "written 2"} in rated(root, "one")
    assert mark(root, "one", two, ident(two, "new two"), choose=True) and standing()[1] == "new two"  # Put back: not bad any more.
    for at in (root, other):
        assert bring_together(at, "one", place, httpx.MockTransport(service)) and sync(at, "one", place, client)
    assert standing(other) == standing()
    assert next(a for a in Answers(other, "one").shown()[two]["history"] if a["text"] == "written 2")["rating"] == "good"
    assert not mark(root, "one", two, "0" * 64, value="good") and not mark(root, "one", two, ident(two, "old two"), value="great")
    assert not mark(root, "one", two, ident(two, "old two"), value="bad", reason="x" * 501)
    assert Answers(root, "one").shown()[two]["if_bad"] == "good"
    # The same from the command line: nothing is written before --regenerate says so.
    monkeypatch.setattr("superevolve.commands.table.signed_in", lambda context: place)
    monkeypatch.setattr("superevolve.commands.table_cell.bring_together", lambda *_, **_kw: True)
    made = httpx.Client
    monkeypatch.setattr("superevolve.commands.table_cell.httpx.Client", lambda: made(transport=httpx.MockTransport(service)))

    def run(*more):
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(["benchmark", "review", "one", *more, "--json"], home=tmp_path, cwd=tmp_path, environ={"LC_ALL": "en"}, stdout=out, stderr=err)
        return json.loads(out.getvalue()) if code == 0 else err.getvalue() + out.getvalue()

    seen = run("1")
    assert seen["task"] == seen["original"] == "first" and seen["standard"] == seen["actual"] == ident(one, "actual") and seen["if_bad"] == "rewrite" and len(asked) == 2
    assert "--regenerate" in run("1", "--rate", "bad", "--reason", "vague") and standing()[0] == "actual"
    seen = run("1", "--rate", "bad", "--reason", "vague", "--regenerate")
    assert len(asked) == 3 and asked[2]["rejected"][-1] == {"text": "actual", "reason": "vague"} and standing()[0] == "written 3" and "state" not in seen
    assert run("1", "--use", ident(one, "actual")[:8])["standard"] == ident(one, "actual")
    assert run("1", "--rate", "good")["history"] and Answers(root, "one").found[one][ident(one, "actual")]["rating"] == "good"
    assert run("2", "--side", "actual", "--rate", "none") and Answers(root, "one").found[two][ident(two, "actual two")]["rating"] is None
    for wrong in (["3"], ["1", "--use", "abc"], ["1", "--regenerate"], ["1", "--side", "actual", "--regenerate"], ["1", "--rate", "good", "--reason", "x"]):
        before = len(asked)
        assert isinstance(run(*wrong), str) and len(asked) == before, wrong
    monkeypatch.setattr("superevolve.commands.table_cell.httpx.Client", made)
    with panel.Panel({"secret": "local", "comparison": page, "archive": str(root), **place}, httpx.MockTransport(service)) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with httpx.Client(base_url=f"http://{server.host}", trust_env=False, headers={"origin": f"http://{server.host}"}) as browser:
                wanted = {"task": "one", "question": two, "answer": ident(two, "new two"), "action": "rate", "value": "bad"}
                assert browser.post(panel.ANSWERS, json=wanted).status_code == 403
                browser.get(panel.PAGE, params={"key": "local"})
                assert browser.get(panel.ANSWERS, params={"task": "../x"}).status_code == 400
                shown = browser.post(panel.ANSWERS, json=wanted).json()[two]
                assert shown["current"] == ident(two, "written 2") and "state" not in shown  # The good one is there already.
                assert browser.post(panel.ANSWERS, json={**wanted, "action": "replace"}).json() == {"done": True}
                assert browser.post(panel.ANSWERS, json={**wanted, "action": "other"}).status_code == 400
                assert browser.get(panel.ANSWERS, params={"task": "one", "fresh": "1"}).json()[two]["current"] == ident(two, "written 2")
        finally:
            server.shutdown()


def test_criteria_wait_for_a_standard_answer_the_person_called_good(tmp_path, monkeypatch):
    from superevolve.comparison import directory, identity, save, versions
    from superevolve.comparison_answers import Answers, confirmed, mark
    from superevolve.comparison_ratings import rate
    from superevolve.comparison_rubrics import asked
    from superevolve.comparison_tasks import link_task
    from superevolve.comparison_workflow import save_workflow
    clock = iter(f"2026-01-01T00:00:{n:02d}.000Z" for n in range(60))
    monkeypatch.setattr("superevolve.comparison_ratings.now", lambda: next(clock))
    monkeypatch.setattr("superevolve.comparison_answers.now", lambda: next(clock))
    root = directory(tmp_path)
    page, _ = snapshot({"rows": [{"original": n, "before": "draft " + n, "after": "actual " + n} for n in ("first", "second")]})
    save(root, page)
    link_task(root, page, "one", "One")
    assert confirmed(root, "one", asked(root, "one") or {}) == {}  # No table to hold answers to yet.
    save_workflow(root, "one", {"source": identity(page), "goal": "clear", "roles": ["answer", "current"]}, versions(root))
    one, two = Answers(root, "one").keys
    assert confirmed(root, "one", asked(root, "one")) == {}
    drafted = Answers(root, "one").first[one]
    assert mark(root, "one", one, drafted, value="fair") and confirmed(root, "one", asked(root, "one")) == {}
    assert mark(root, "one", one, drafted, value="good")
    ready = confirmed(root, "one", asked(root, "one"))
    assert set(ready) == {one} and ready[one]["answers"] == [{"text": "draft first", "rating": "good"}, {"text": "actual first"}]
    # The other column's answer, called good, stands in for a bad draft: criteria are written from it alone.
    assert mark(root, "one", two, Answers(root, "one").first[two], value="bad") and rate(root, identity(page), 2, "after", "good")
    assert confirmed(root, "one", asked(root, "one"))[two]["answers"] == [{"text": "actual second", "rating": "good"}]


def test_a_table_is_told_by_what_is_given_and_the_old_command_names_the_new_one(tmp_path):
    from superevolve.commands.table import adds_to

    row = {"original": "guide", "before": "a", "after": "b"}
    assert adds_to({"columns": ["Task", "A", "B"], "rows": [row]}) is None and adds_to({"rows": [row]}) is None and adds_to([row]) is None
    assert adds_to({"rows": [{"case": "one", "standard": {"reply": "a"}}]}) == adds_to({"runs": [{"id": "a", "name": "A"}]}) == "contents"
    assert adds_to({"source": "0" * 64, "roles": ["answer", "current"]}) == "workflow"

    def run(*args):
        out, err = io.StringIO(), io.StringIO()
        return cli.main(list(args), cwd=tmp_path, home=tmp_path, environ={"LC_ALL": "en"}, stdout=out, stderr=err), err.getvalue()
    assert all("se eval table" in run("compare", *more)[1] for more in ([], ["x.json"], ["--task", "one"]))
    assert "No such file, evaluation run or saved task: missing.json" in run("eval", "table", "missing.json")[1]
    (tmp_path / "fill.json").write_text(json.dumps({"rows": [{"case": "one", "standard": {"reply": "a"}}]}))
    assert "--task" in run("eval", "table", "fill.json")[1]
    assert run("eval", "table", "a", "b", "c")[0] == 2

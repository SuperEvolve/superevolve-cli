import hashlib
import json
import shutil
import tarfile

import httpx
from se_fake import FakeApi, error, se

SKILL = "---\nname: {name}\ndescription: Use se for SuperEvolve.\n---\n\nRun `se --help`.\n"


def bundle_dir(root, names=("superevolve",)):
    for name in names:
        (root / "skills" / name / "scripts").mkdir(parents=True)
        (root / "skills" / name / "SKILL.md").write_text(SKILL.format(name=name))
        (root / "skills" / name / "scripts" / "run.sh").write_text("se run \"$@\"\n")
    (root / "agent.json").write_text("{}")
    return root


def bundle_tar(tmp_path, names=("superevolve",)):
    source = bundle_dir(tmp_path / "source", names)
    archive = tmp_path / "skills.tar.gz"
    with tarfile.open(archive, "w:gz") as packed:
        packed.add(source / "skills", arcname="skills")
    return archive, hashlib.sha256(archive.read_bytes()).hexdigest()


def test_install_from_a_directory_into_the_default_targets(tmp_path):
    source = bundle_dir(tmp_path / "agent-packages")
    ran = se(["skill", "install", "--from", str(source), "--json"], home=tmp_path / "home", env={}, cwd=tmp_path)
    assert ran.code == 0, ran.err
    home = tmp_path / "home"
    for directory in (home / ".claude" / "skills", home / ".agents" / "skills"):
        assert (directory / "superevolve" / "SKILL.md").read_text().startswith("---\nname: superevolve")
        record = json.loads((directory / ".superevolve-skills.json").read_text())
        assert (record["skills"], record["sha256"], record["channel"]) == (["superevolve"], None, "prod")
    assert [target["target"] for target in ran.json()["targets"]] == ["claude", "agents"]


def test_install_from_a_bundle_checks_its_digest_and_goes_where_the_target_says(tmp_path):
    archive, digest = bundle_tar(tmp_path)
    ran = se(["skill", "install", "--from", str(archive), "--sha256", digest, "--target", "cursor", "--target", "codex", "--project", "--json"],
             home=tmp_path / "home", env={}, cwd=tmp_path / "project")
    assert ran.code == 0, ran.err
    assert (tmp_path / "project" / ".cursor" / "skills" / "superevolve" / "scripts" / "run.sh").is_file()
    assert (tmp_path / "project" / ".agents" / "skills" / "superevolve" / "SKILL.md").is_file()
    assert ran.json()["sha256"] == digest and not (tmp_path / "home").exists()
    custom = se(["skill", "install", "--from", str(archive), "--target", str(tmp_path / "mine")], home=tmp_path / "home", env={}, cwd=tmp_path)
    assert custom.code == 0 and (tmp_path / "mine" / "superevolve" / "SKILL.md").is_file()
    wrong = se(["skill", "install", "--from", str(archive), "--sha256", "0" * 64, "--target", str(tmp_path / "other"), "--json"], home=tmp_path, env={}, cwd=tmp_path)
    assert (wrong.code, wrong.error()["code"], (tmp_path / "other").exists()) == (6, "digest_mismatch", False)


def test_install_never_overwrites_a_skill_it_did_not_put_there(tmp_path):
    source = bundle_dir(tmp_path / "agent-packages")
    mine = tmp_path / "skills-dir" / "superevolve"
    mine.mkdir(parents=True)
    (mine / "SKILL.md").write_text("my own")
    ran = se(["skill", "install", "--from", str(source), "--target", str(tmp_path / "skills-dir"), "--json"], home=tmp_path, env={}, cwd=tmp_path)
    assert (ran.code, ran.error()["code"], (mine / "SKILL.md").read_text()) == (4, "skills_conflict", "my own")


def test_update_replaces_what_it_installed_and_drops_skills_the_bundle_no_longer_has(tmp_path):
    target = tmp_path / "skills-dir"
    old = bundle_dir(tmp_path / "v1", ("superevolve", "superevolve-legacy"))
    assert se(["skill", "install", "--from", str(old), "--target", str(target)], home=tmp_path, env={}, cwd=tmp_path).code == 0
    (target / "unrelated").mkdir()
    new = bundle_dir(tmp_path / "v2")
    (new / "skills" / "superevolve" / "SKILL.md").write_text(SKILL.format(name="superevolve") + "v2\n")
    ran = se(["skill", "update", "--from", str(new), "--target", str(target), "--json"], home=tmp_path, env={}, cwd=tmp_path)
    assert ran.code == 0, ran.err
    assert ran.json()["targets"][0]["removed"] == ["superevolve-legacy"]
    assert sorted(path.name for path in target.iterdir()) == [".superevolve-skills.json", "superevolve", "unrelated"]
    assert (target / "superevolve" / "SKILL.md").read_text().endswith("v2\n")
    nothing = se(["skill", "update", "--from", str(new), "--target", str(tmp_path / "empty"), "--json"], home=tmp_path, env={}, cwd=tmp_path)
    assert (nothing.code, nothing.error()["code"]) == (4, "skills_not_installed")


def published(tmp_path, names=("superevolve",), name="release", hosted="# 小火花\n"):
    """A release as agent-packages publishes it: skills/ and hosted/ in a tar.gz, and its pointer."""
    source = bundle_dir(tmp_path / f"{name}-source", names)
    (source / "hosted" / "flame").mkdir(parents=True)
    (source / "hosted" / "flame" / "AGENTS.md").write_text(hosted)
    archive = tmp_path / f"{name}.tar.gz"
    with tarfile.open(archive, "w:gz") as packed:
        packed.add(source / "hosted", arcname="hosted")
        packed.add(source / "skills", arcname="skills")
    body = archive.read_bytes()
    digest = hashlib.sha256(body).hexdigest()
    return body, digest, {"package": "agent-packages", "channel": "prod", "sha256": digest, "size_bytes": len(body), "source_commit": "1" * 40,
                          "published_at": "2026-12-06T08:00:00Z"}


def channel_api(body, digest, pointer, served=None):
    return FakeApi({
        "GET /v1/packages/agent-packages/{channel}": lambda request: {**pointer, "channel": request.url.path.rsplit("/", 1)[1]},
        "GET /v1/packages/agent-packages/bundles/{digest}": httpx.Response(200, content=body if served is None else served, headers={"x-bundle-sha256": digest}),
    })


def bundle_requests(api):
    return [request.url.path for request in api.sent if "/bundles/" in request.url.path]


def test_default_install_and_update_use_builtin_skills_offline(tmp_path):
    home = tmp_path / "home"
    ran = se(["skill", "install", "--json"], home=home, env={}, cwd=tmp_path)
    assert ran.code == 0, ran.err
    payload = ran.json()
    expected = ["se-cli", "superevolve-benchmark", "superevolve-eval", "superevolve-evolve", "superevolve-starter-benchmark"]
    assert payload["skills"] == expected
    assert payload["source"].startswith("builtin se ")
    assert len(payload["sha256"]) == 64
    for directory in (home / ".claude" / "skills", home / ".agents" / "skills"):
        record = json.loads((directory / ".superevolve-skills.json").read_text())
        assert (record["channel"], record["skills"], record["sha256"]) == ("builtin", expected, payload["sha256"])
        for name in expected:
            assert (directory / name / "SKILL.md").is_file()
    # update follows the recorded builtin channel offline too.
    updated = se(["skill", "update", "--json"], home=home, env={}, cwd=tmp_path)
    assert updated.code == 0, updated.err
    assert (updated.json()["skills"], updated.json()["sha256"]) == (expected, payload["sha256"])


def test_with_channel_the_channels_version_is_installed_under_the_pointers_digest(tmp_path):
    body, digest, pointer = published(tmp_path)
    api = channel_api(body, digest, pointer)
    ran = se(["skill", "install", "--channel", "prod", "--json"], home=tmp_path / "home", api=api, cwd=tmp_path)
    assert ran.code == 0, ran.err
    assert [request.url.path for request in api.sent] == ["/v1/packages/agent-packages/prod", f"/v1/packages/agent-packages/bundles/{digest}"]
    for directory in (tmp_path / "home" / ".claude" / "skills", tmp_path / "home" / ".agents" / "skills"):
        record = json.loads((directory / ".superevolve-skills.json").read_text())
        assert (record["source"], record["sha256"], record["channel"], record["skills"]) == ("channel prod", digest, "prod", ["superevolve"])
        assert (directory / "superevolve" / "SKILL.md").is_file() and not (directory / "hosted").exists()
    # update follows the channel the record names.
    beta = se(["skill", "update", "--channel", "beta", "--json"], home=tmp_path / "home", api=api, cwd=tmp_path)
    assert (beta.code, beta.json()["sha256"], api.sent[-2].url.path) == (0, digest, "/v1/packages/agent-packages/beta")


def test_bytes_that_are_not_the_pointers_change_nothing(tmp_path):
    body, digest, pointer = published(tmp_path)
    ran = se(["skill", "install", "--channel", "prod", "--json"], home=tmp_path / "home", api=channel_api(body, digest, pointer, served=b"swapped bytes"), cwd=tmp_path)
    assert (ran.code, ran.error()["code"], ran.error()["expected"]) == (6, "digest_mismatch", digest)
    assert not (tmp_path / "home" / ".claude").exists()
    nothing = FakeApi({"GET /v1/packages/agent-packages/{channel}": error(404, "channel_not_found")})
    missing = se(["skill", "install", "--channel", "canary", "--json"], home=tmp_path / "home", api=nothing, cwd=tmp_path)
    assert (missing.code, missing.error()["code"]) == (4, "channel_not_found")
    assert se(["skill", "install", "--channel", "Prod!"], home=tmp_path, api=nothing, cwd=tmp_path).code == 2


def test_sync_installs_a_new_version_with_its_whole_package_and_then_does_nothing_until_the_pointer_moves(tmp_path):
    home = tmp_path / "home"
    body, digest, pointer = published(tmp_path, name="v1", hosted="# 小火花 v1\n")
    api = channel_api(body, digest, pointer)
    sync = ["skill", "sync", "--target", "claude", "--target", "agents", "--package-dir", str(tmp_path / "pkg"), "--json"]
    first = se(sync, home=home, api=api, cwd=tmp_path)
    assert first.code == 0, first.err
    assert (first.json()["changed"], first.json()["sha256"]) == (True, digest)
    assert (tmp_path / "pkg" / "current" / "hosted" / "flame" / "AGENTS.md").read_text() == "# 小火花 v1\n"
    assert sorted(path.name for path in (tmp_path / "pkg").iterdir()) == sorted([digest, "current"])
    assert (home / ".agents" / "skills" / "superevolve" / "SKILL.md").is_file()

    # Unchanged: the pointer is read, nothing is downloaded or touched.
    stamp = (home / ".claude" / "skills" / ".superevolve-skills.json").stat().st_mtime_ns
    again = se(sync, home=home, api=api, cwd=tmp_path)
    assert (again.code, again.json()["changed"], len(bundle_requests(api))) == (0, False, 1)
    assert (home / ".claude" / "skills" / ".superevolve-skills.json").stat().st_mtime_ns == stamp

    # A skill removed by hand is not the version installed any more.
    shutil.rmtree(home / ".agents" / "skills" / "superevolve")
    repaired = se(sync, home=home, api=api, cwd=tmp_path)
    assert (repaired.json()["changed"], (home / ".agents" / "skills" / "superevolve" / "SKILL.md").is_file()) == (True, True)

    # The pointer moves: the new version replaces the old, which is removed from the package directory.
    body2, digest2, pointer2 = published(tmp_path, names=("superevolve", "superevolve-eval"), name="v2", hosted="# 小火花 v2\n")
    moved = se(sync, home=home, api=channel_api(body2, digest2, pointer2), cwd=tmp_path)
    assert (moved.code, moved.json()["changed"], moved.json()["skills"]) == (0, True, ["superevolve", "superevolve-eval"])
    assert (tmp_path / "pkg" / "current" / "hosted" / "flame" / "AGENTS.md").read_text() == "# 小火花 v2\n"
    assert sorted(path.name for path in (tmp_path / "pkg").iterdir()) == sorted([digest2, "current"])


def test_sync_on_a_new_sandbox_puts_its_skills_back_beside_the_members_own_in_the_skills_directories_it_finds(tmp_path):
    """With storage efs the skills directories are on the member's Filespace and outlive the sandbox;
    the package directory is on the instance's disk and does not. On a new sandbox, and on every
    version after, sync puts its own skills back and leaves the member's as they are."""
    home = tmp_path / "home"
    targets = (home / ".claude" / "skills", home / ".agents" / "skills")

    def sync(package_dir, release):
        return se(["skill", "sync", "--target", "claude", "--target", "agents", "--package-dir", str(package_dir), "--json"],
                  home=home, api=channel_api(*release), cwd=tmp_path)

    v1 = published(tmp_path, name="v1")
    assert sync(tmp_path / "first-sandbox", v1).code == 0
    member = SKILL.format(name="member-notes")
    for skills in targets:
        (skills / "member-notes").mkdir()
        (skills / "member-notes" / "SKILL.md").write_text(member)

    v2 = published(tmp_path, names=("superevolve", "superevolve-eval"), name="v2")
    for release in (v1, v2):
        ran = sync(tmp_path / "second-sandbox", release)
        # The record on the Filespace alone never makes sync skip: the package, with the hosted
        # instructions every turn copies to where its driver reads them, is on the instance's disk.
        assert (ran.code, ran.json()["changed"]) == (0, True), ran.err
        assert (tmp_path / "second-sandbox" / "current" / "hosted" / "flame" / "AGENTS.md").read_text() == "# 小火花\n"
        for skills in targets:
            assert (skills / "member-notes" / "SKILL.md").read_text() == member
            assert (skills / "superevolve" / "SKILL.md").is_file()
    for skills in targets:
        assert sorted(path.name for path in skills.iterdir()) == [".superevolve-skills.json", "member-notes", "superevolve", "superevolve-eval"]


def test_sync_that_cannot_read_the_pointer_fails_and_changes_nothing(tmp_path):
    down = FakeApi({"GET /v1/packages/agent-packages/{channel}": error(503, "storage_unavailable")})
    ran = se(["skill", "sync", "--package-dir", str(tmp_path / "pkg"), "--json"], home=tmp_path / "home", api=down, cwd=tmp_path)
    assert (ran.code, ran.error()["code"]) == (5, "storage_unavailable")
    assert not (tmp_path / "home").exists() and not (tmp_path / "pkg").exists()
    unconfigured = se(["skill", "sync", "--json"], home=tmp_path / "home", env={}, cwd=tmp_path)
    assert (unconfigured.code, unconfigured.error()["code"]) == (3, "not_configured")


def test_a_bundle_that_is_not_skills_is_refused(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    bad_name = bundle_dir(tmp_path / "bad", ("Bad_Name",))
    for source in (empty, bad_name):
        ran = se(["skill", "install", "--from", str(source), "--target", str(tmp_path / "t"), "--json"], home=tmp_path, env={}, cwd=tmp_path)
        assert (ran.code, ran.error()["code"]) == (2, "skills_bundle_invalid")
    escape = tmp_path / "escape.tar.gz"
    with tarfile.open(escape, "w:gz") as packed:
        info = tarfile.TarInfo("../outside.txt")
        packed.addfile(info)
    ran = se(["skill", "install", "--from", str(escape), "--target", str(tmp_path / "t"), "--json"], home=tmp_path, env={}, cwd=tmp_path)
    assert (ran.code, ran.error()["code"], (tmp_path / "outside.txt").exists()) == (2, "skills_bundle_invalid", False)


def test_a_conflict_in_any_target_changes_no_target(tmp_path):
    source = bundle_dir(tmp_path / "agent-packages")
    home = tmp_path / "home"
    (home / ".agents" / "skills" / "superevolve").mkdir(parents=True)
    ran = se(["skill", "install", "--from", str(source), "--json"], home=home, env={}, cwd=tmp_path)
    assert (ran.code, ran.error()["code"], (home / ".claude").exists()) == (4, "skills_conflict", False)


def test_update_finds_every_tools_install_and_refuses_a_record_naming_a_path(tmp_path):
    source = bundle_dir(tmp_path / "agent-packages")
    home = tmp_path / "home"
    assert se(["skill", "install", "--from", str(source), "--target", "cursor"], home=home, env={}, cwd=tmp_path).code == 0
    ran = se(["skill", "update", "--from", str(source), "--json"], home=home, env={}, cwd=tmp_path)
    assert (ran.code, [target["target"] for target in ran.json()["targets"]]) == (0, ["cursor"])
    record = home / ".cursor" / "skills" / ".superevolve-skills.json"
    record.write_text(json.dumps({"skills": ["../precious"], "channel": "prod"}))
    (home / ".cursor" / "precious").mkdir()
    ran = se(["skill", "update", "--from", str(source), "--json"], home=home, env={}, cwd=tmp_path)
    assert (ran.code, ran.error()["code"], (home / ".cursor" / "precious").exists()) == (2, "skills_record_invalid", True)


def test_list_shows_every_directory_the_skills_are_in_and_uninstall_removes_only_what_se_put_there(tmp_path):
    home = tmp_path / "home"
    source = bundle_dir(tmp_path / "agent-packages", ("superevolve", "superevolve-eval"))
    assert se(["skill", "install", "--from", str(source)], home=home, env={}, cwd=tmp_path).code == 0
    listed = se(["skill", "list"], home=home, env={}, cwd=tmp_path)
    assert listed.code == 0, listed.err
    header, *rows = listed.out.splitlines()
    assert header.split() == ["Directory", "Skills", "Channel", "sha256", "Installed"]
    assert [row.split()[:4] for row in rows] == [[str(home / ".claude" / "skills"), "superevolve,", "superevolve-eval", "prod"],
                                                 [str(home / ".agents" / "skills"), "superevolve,", "superevolve-eval", "prod"]]
    as_json = se(["skill", "list", "--json"], home=home, env={}, cwd=tmp_path).json()["installed"]
    assert [(entry["directory"], entry["skills"], entry["sha256"]) for entry in as_json] == [
        (str(home / ".claude" / "skills"), ["superevolve", "superevolve-eval"], None), (str(home / ".agents" / "skills"), ["superevolve", "superevolve-eval"], None)]
    # A skill of the member's own beside them stays.
    (home / ".claude" / "skills" / "mine").mkdir()
    (home / ".claude" / "skills" / "mine" / "SKILL.md").write_text("my own")
    removed = se(["skill", "uninstall", "--target", "claude"], home=home, env={}, cwd=tmp_path)
    assert removed.out == f"Removed superevolve, superevolve-eval from {home / '.claude' / 'skills'}\n"
    assert sorted(path.name for path in (home / ".claude" / "skills").iterdir()) == ["mine"]
    assert (home / ".agents" / "skills" / "superevolve" / "SKILL.md").is_file()
    assert se(["skill", "uninstall", "--json"], home=home, env={}, cwd=tmp_path).json()["removed"] == [
        {"target": "codex", "directory": str(home / ".agents" / "skills"), "skills": ["superevolve", "superevolve-eval"]}]
    # Nothing left: both say so and succeed, so an agent can run them again.
    assert se(["skill", "list"], home=home, env={}, cwd=tmp_path).out == "The SuperEvolve skills are not installed in any of these directories: se skill install\n"
    again = se(["skill", "uninstall", "--json"], home=home, env={}, cwd=tmp_path)
    assert (again.code, again.json()) == (0, {"removed": []})


def test_sync_keeps_its_package_dir_flag_out_of_the_help(tmp_path):
    shown = se(["skill", "sync", "--help"], home=tmp_path, env={}).out
    assert "--package-dir" not in shown and "--channel" in shown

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


def test_the_only_skill_command_is_sync(tmp_path):
    # People get the skills with the plugin (se agent setup).
    for gone in ("install", "update", "list", "uninstall"):
        ran = se(["skill", gone, "--json"], home=tmp_path, env={}, cwd=tmp_path)
        assert (ran.code, ran.error()["code"]) == (2, "usage"), gone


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


def test_sync_goes_where_the_target_and_the_channel_say(tmp_path):
    body, digest, pointer = published(tmp_path)
    api = channel_api(body, digest, pointer)
    home, project = tmp_path / "home", tmp_path / "project"
    ran = se(["skill", "sync", "--json"], home=home, api=api, cwd=tmp_path)
    assert ran.code == 0, ran.err
    assert [request.url.path for request in api.sent][-2:] == ["/v1/packages/agent-packages/prod", f"/v1/packages/agent-packages/bundles/{digest}"]
    for directory in (home / ".claude" / "skills", home / ".agents" / "skills"):
        record = json.loads((directory / ".superevolve-skills.json").read_text())
        assert (record["source"], record["sha256"], record["channel"], record["skills"]) == ("channel prod", digest, "prod", ["superevolve"])
        assert (directory / "superevolve" / "SKILL.md").is_file() and not (directory / "hosted").exists()
    beta = se(["skill", "sync", "--channel", "beta", "--target", "cursor", "--target", str(tmp_path / "mine"), "--project", "--json"], home=home, api=api, cwd=project)
    assert (beta.code, beta.json()["sha256"], api.sent[-2].url.path) == (0, digest, "/v1/packages/agent-packages/beta")
    assert (project / ".cursor" / "skills" / "superevolve" / "scripts" / "run.sh").is_file()
    assert (tmp_path / "mine" / "superevolve" / "SKILL.md").is_file()


def test_bytes_that_are_not_the_pointers_change_nothing(tmp_path):
    body, digest, pointer = published(tmp_path)
    ran = se(["skill", "sync", "--channel", "prod", "--json"], home=tmp_path / "home", api=channel_api(body, digest, pointer, served=b"swapped bytes"), cwd=tmp_path)
    assert (ran.code, ran.error()["code"], ran.error()["expected"]) == (6, "digest_mismatch", digest)
    assert not (tmp_path / "home" / ".claude").exists()
    nothing = FakeApi({"GET /v1/packages/agent-packages/{channel}": error(404, "channel_not_found")})
    missing = se(["skill", "sync", "--channel", "canary", "--json"], home=tmp_path / "home", api=nothing, cwd=tmp_path)
    assert (missing.code, missing.error()["code"]) == (4, "channel_not_found")
    assert se(["skill", "sync", "--channel", "Prod!"], home=tmp_path, api=nothing, cwd=tmp_path).code == 2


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
    def packed(name, fill):
        archive = tmp_path / f"{name}.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            fill(tar)
        body = archive.read_bytes()
        digest = hashlib.sha256(body).hexdigest()
        return body, digest, {"package": "agent-packages", "channel": "prod", "sha256": digest, "size_bytes": len(body), "source_commit": "1" * 40,
                              "published_at": "2026-12-06T08:00:00Z"}

    bad_name = bundle_dir(tmp_path / "bad", ("Bad_Name",))
    for name, fill in (("empty", lambda tar: tar.addfile(tarfile.TarInfo("readme"))), ("name", lambda tar: tar.add(bad_name / "skills", arcname="skills")),
                       ("escape", lambda tar: tar.addfile(tarfile.TarInfo("../outside.txt")))):
        ran = se(["skill", "sync", "--target", str(tmp_path / "t"), "--json"], home=tmp_path / "home", api=channel_api(*packed(name, fill)), cwd=tmp_path)
        assert (ran.code, ran.error()["code"]) == (2, "skills_bundle_invalid"), name
    assert not (tmp_path / "outside.txt").exists() and not (tmp_path / "t").exists()


def test_a_conflict_in_any_target_changes_no_target(tmp_path):
    home = tmp_path / "home"
    mine = home / ".agents" / "skills" / "superevolve"
    mine.mkdir(parents=True)
    (mine / "SKILL.md").write_text("my own")
    ran = se(["skill", "sync", "--json"], home=home, api=channel_api(*published(tmp_path)), cwd=tmp_path)
    assert (ran.code, ran.error()["code"], (home / ".claude").exists(), (mine / "SKILL.md").read_text()) == (4, "skills_conflict", False, "my own")


def test_sync_drops_skills_the_bundle_no_longer_has_and_leaves_the_rest(tmp_path):
    target = tmp_path / "skills-dir"
    sync = ["skill", "sync", "--target", str(target), "--json"]
    old = published(tmp_path, names=("superevolve", "superevolve-legacy"), name="v1")
    assert se(sync, home=tmp_path / "home", api=channel_api(*old), cwd=tmp_path).code == 0
    (target / "unrelated").mkdir()
    ran = se(sync, home=tmp_path / "home", api=channel_api(*published(tmp_path, name="v2")), cwd=tmp_path)
    assert ran.json()["targets"][0]["removed"] == ["superevolve-legacy"]
    assert sorted(path.name for path in target.iterdir()) == [".superevolve-skills.json", "superevolve", "unrelated"]


def test_a_record_naming_a_path_is_refused(tmp_path):
    skills = tmp_path / "home" / ".cursor" / "skills"
    skills.mkdir(parents=True)
    (skills / ".superevolve-skills.json").write_text(json.dumps({"skills": ["../precious"], "channel": "prod"}))
    (skills.parent / "precious").mkdir()
    ran = se(["skill", "sync", "--target", "cursor", "--json"], home=tmp_path / "home", api=channel_api(*published(tmp_path)), cwd=tmp_path)
    assert (ran.code, ran.error()["code"], (skills.parent / "precious").exists()) == (2, "skills_record_invalid", True)


def test_sync_keeps_its_package_dir_flag_out_of_the_help(tmp_path):
    shown = se(["skill", "sync", "--help"], home=tmp_path, env={}).out
    assert "--package-dir" not in shown and "--channel" in shown

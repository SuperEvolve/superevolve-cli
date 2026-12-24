"""se updating itself: when it starts, how often, and who can turn it off."""

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from se_fake import se

from superevolve import autoupdate, install


@pytest.fixture
def started(monkeypatch):
    ran: list[list[str]] = []

    def popen(command, **given):
        ran.append(command)
        return SimpleNamespace(returncode=None)

    monkeypatch.setattr(subprocess, "Popen", popen)
    monkeypatch.setattr(install, "in_sandbox", lambda: False)
    monkeypatch.setattr(install, "where", lambda: install.Install("uv-tool", Path("/x")))
    return ran


def test_it_starts_once_in_six_hours(started, tmp_path, monkeypatch):
    assert autoupdate.start(tmp_path, {}) and not autoupdate.start(tmp_path, {})
    assert len(started) == 1 and started[0][-2:] == ["update", "--json"]
    now = autoupdate.time.time()
    monkeypatch.setattr(autoupdate.time, "time", lambda: now + autoupdate.EVERY_SECONDS)
    assert autoupdate.start(tmp_path, {}) and len(started) == 2
    assert len(list((tmp_path / autoupdate.DIRECTORY).iterdir())) == 1


@pytest.mark.parametrize("environ", [{"SE_AUTO_UPDATE": "0"}, {"SE_SESSION_ID": "s"}, {"CI": "true"}])
def test_it_leaves_these_alone(started, tmp_path, environ):
    assert not autoupdate.start(tmp_path, environ) and started == []


def test_one_that_pip_put_in_an_environment_is_that_projects(started, tmp_path, monkeypatch):
    monkeypatch.setattr(install, "where", lambda: install.Install("pip", Path("/x")))
    assert not autoupdate.start(tmp_path, {}) and started == []


def test_where_it_cannot_mark_the_attempt_nothing_starts(started, tmp_path):
    (tmp_path / ".config").write_text("not a directory")
    assert not autoupdate.start(tmp_path, {}) and started == []


def test_it_is_turned_off_and_on(started, tmp_path):
    said = se(["update", "--auto", "off", "--json"], home=tmp_path, api=None)
    assert json.loads(said.out) == {"auto": False, "disabled_by": "config"} and not autoupdate.start(tmp_path, {})
    assert json.loads(se(["update", "--auto", "on", "--json"], home=tmp_path, api=None).out) == {"auto": True}
    assert autoupdate.start(tmp_path, {})

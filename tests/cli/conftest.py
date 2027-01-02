import sys
from pathlib import Path

import pytest

# The tests import their fake API as a sibling module.
sys.path.insert(0, str(Path(__file__).parent))

from superevolve import i18n, telemetry  # noqa: E402


@pytest.fixture(autouse=True)
def english_unless_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    """se speaks the language of the environment a test gives it; this machine's own system
    language (macOS) never leaks in. A test that wants Chinese sets LC_ALL=zh_CN.UTF-8."""
    monkeypatch.setattr(i18n, "_macos_language", lambda: None)


@pytest.fixture(autouse=True)
def tables_stay(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """A test looks at the tables a command worked on after it is over; test_comparison_work.py asks with the mark
    `leaves` for what happens to them then."""
    if request.node.get_closest_marker("leaves") is None:
        from superevolve.comparison_work import Use
        monkeypatch.setattr(Use, "leave", lambda *_args, **_options: [])


@pytest.fixture(autouse=True)
def nothing_reported(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """A command's own calls, files and words are what a test is about; test_se_telemetry.py asks for
    the report with the mark `telemetry`."""
    if request.node.get_closest_marker("telemetry") is None:
        monkeypatch.setattr(telemetry, "report", lambda *_args, **_options: None)

import sys
from pathlib import Path

import pytest

# The tests import their fake API as a sibling module.
sys.path.insert(0, str(Path(__file__).parent))

from superevolve import i18n  # noqa: E402


@pytest.fixture(autouse=True)
def english_unless_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    """se speaks the language of the environment a test gives it; this machine's own system
    language (macOS) never leaks in. A test that wants Chinese sets LC_ALL=zh_CN.UTF-8."""
    monkeypatch.setattr(i18n, "_macos_language", lambda: None)

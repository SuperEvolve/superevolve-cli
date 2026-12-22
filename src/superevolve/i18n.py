"""The language `se` speaks to a person: Chinese when the system is set to Chinese, English otherwise.

Text for a person is written in English in the source and goes through `_` (or `ngettext` when a
count changes the words); the Chinese comes from locale/zh/LC_MESSAGES/superevolve.mo, compiled
from the .po beside it (`uv run python scripts/catalog.py` keeps both in step with the source, and
tests/cli/test_catalog.py fails when they drift). Codes, JSON keys and values a program reads never
go through `_`, so they never change with the language. Text is translated when it is shown, so
text a module would build as it loads, before the language is known, is built by a function."""

from __future__ import annotations

import ctypes
import gettext
import sys
from collections.abc import Mapping
from contextlib import contextmanager
from pathlib import Path

LOCALE_DIR = Path(__file__).parent / "locale"
DOMAIN = "superevolve"

_active: gettext.NullTranslations = gettext.NullTranslations()
_spoken = "en"


def system_language(environ: Mapping[str, str]) -> str:
    """"zh" or "en". A locale set on purpose comes first (LC_ALL, then LC_MESSAGES). On macOS the
    language the system is set to comes next: Terminal and iTerm set LANG from the region, so a
    Chinese system in a US region still says LANG=en_US.UTF-8. LANG comes last."""
    for name in ("LC_ALL", "LC_MESSAGES"):
        if environ.get(name):
            return _language(environ[name])
    if sys.platform == "darwin":
        preferred = _macos_language()
        if preferred is not None:
            return _language(preferred)
    return _language(environ.get("LANG", ""))


def _language(tag: str) -> str:
    return "zh" if tag.lower().startswith("zh") else "en"


def _macos_language() -> str | None:
    """The first of the system's preferred languages (e.g. "zh-Hans-CN"), as CoreFoundation gives
    them; None when the list is empty, as it is for a process with no user session."""
    foundation = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    foundation.CFLocaleCopyPreferredLanguages.restype = ctypes.c_void_p
    foundation.CFArrayGetCount.argtypes = [ctypes.c_void_p]
    foundation.CFArrayGetCount.restype = ctypes.c_long
    foundation.CFArrayGetValueAtIndex.argtypes = [ctypes.c_void_p, ctypes.c_long]
    foundation.CFArrayGetValueAtIndex.restype = ctypes.c_void_p
    foundation.CFStringGetCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32]
    foundation.CFStringGetCString.restype = ctypes.c_bool
    foundation.CFRelease.argtypes = [ctypes.c_void_p]
    languages = foundation.CFLocaleCopyPreferredLanguages()
    try:
        if foundation.CFArrayGetCount(languages) == 0:
            return None
        buffer = ctypes.create_string_buffer(64)
        utf8 = 0x08000100
        if not foundation.CFStringGetCString(foundation.CFArrayGetValueAtIndex(languages, 0), buffer, len(buffer), utf8):
            raise OSError("CoreFoundation could not give the system's language as UTF-8")
        return buffer.value.decode()
    finally:
        foundation.CFRelease(languages)


def activate(language: str) -> None:
    """Speaks `language` ("zh" or "en") from here on. A missing Chinese catalog is a broken install
    and raises: it never quietly turns into English."""
    global _active, _spoken
    _active = gettext.translation(DOMAIN, LOCALE_DIR, languages=["zh"]) if language == "zh" else gettext.NullTranslations()
    _spoken = language


def spoken() -> str:
    """"zh" or "en", as activate set it: for text a service gives in both languages."""
    return _spoken


def _(message: str) -> str:
    return _active.gettext(message)


def ngettext(singular: str, plural: str, count: int) -> str:
    return _active.ngettext(singular, plural, count)


@contextmanager
def task_locale(language: str):
    previous = spoken()
    try:
        activate(language)
        yield
    finally:
        activate(previous)

"""A text of a table put into the language its reader chose by SuperEval, and kept here so that it is paid for once."""

from __future__ import annotations

import hashlib
import json
import threading
from collections.abc import Mapping
from pathlib import Path

import httpx

from .comparison_ratings import write
from .comparison_sync import headers

ROUTE = "/v1/translations"
SECONDS = 300
CHINESE = "zh-Hans"
LANGUAGES = (CHINESE, "zh-Hant", "en", "ja", "ko", "es", "fr", "de", "pt", "ru", "ar")
_asking: dict[str, threading.Lock] = {}
_guard = threading.Lock()


def translate(root: Path, text: str, place: Mapping[str, str], to: str = CHINESE) -> dict:
    """{"text": ...}, or {"code": ...} when there is none."""
    name = hashlib.sha256((text if to == CHINESE else f"{to}\n{text}").encode()).hexdigest()
    path = root / "translations" / (name + ".json")
    with _guard:
        lock = _asking.setdefault(name, threading.Lock())
    with lock:  # The same text in two cells is asked for once.
        try:
            kept = json.loads(path.read_text(encoding="utf-8"))["text"]
            if isinstance(kept, str) and kept:
                return {"text": kept}
        except (OSError, ValueError, KeyError, TypeError):
            pass
        if not place:
            return {"code": "unauthorized"}
        try:
            answer = httpx.post(place["eval"] + ROUTE, json={"text": text, **({} if to == CHINESE else {"to": to})}, headers=headers(place), timeout=SECONDS)
            said = answer.json()
        except (httpx.HTTPError, ValueError):
            return {"code": "unavailable"}
        if answer.status_code == 200 and isinstance(said, dict) and isinstance(said.get("text"), str) and said["text"].strip():
            write(path, {"text": said["text"], "model": said.get("model")})
            return {"text": said["text"]}
        code = (said.get("error") or {}).get("code") if isinstance(said, dict) else None
        return {"code": "unauthorized" if answer.status_code == 401 else "not_offered" if answer.status_code == 404 else code or "unavailable"}

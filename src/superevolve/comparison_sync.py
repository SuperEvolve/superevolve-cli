"""Whose workspace the tables of this computer are kept in, and how it is asked."""
from __future__ import annotations

import hashlib
from collections.abc import Mapping

from .config import Settings


def remote(settings: Settings, environ: Mapping[str, str]) -> dict[str, str]:
    """Where the member's tables are kept; {} when not signed in."""
    service = settings.services.get("eval") or settings.api
    if settings.key is None or service is None:
        return {}
    # A member sandbox is refused unless it names the conversation it works in.
    session = environ.get("SE_SESSION_ID")
    return {"eval": service, "key": settings.key, "workspace": environ.get("SE_WORKSPACE_ID") or "", **({"session": session} if session else {})}


def account(place: Mapping[str, str]) -> str:
    return hashlib.sha256("\n".join((place["eval"], place["key"], place["workspace"])).encode()).hexdigest()


def headers(place: Mapping[str, str]) -> dict[str, str]:
    from . import CLIENT
    return {"authorization": f"Bearer {place['key']}", "x-se-client": CLIENT, **({"x-workspace-id": place["workspace"]} if place["workspace"] else {}),
            **({"x-session-id": place["session"]} if place.get("session") else {})}

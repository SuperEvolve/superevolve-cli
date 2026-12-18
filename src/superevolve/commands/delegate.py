"""Keep idempotency keys on disk across retries until the server answers."""

from __future__ import annotations

import hashlib
import json
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from uuid import uuid4

from superevolve_sdk import ApiConnectionError, ApiError, Client

from ..context import Context
from ..errors import UNAVAILABLE, USAGE, CliError, unanswered
from ..i18n import _


@contextmanager
def delivery(context: Context, engine: str, intent: Any, explicit: str | None, *, flag: str = "--message-id") -> Iterator[str]:
    """An unanswered message keeps its id across CLI invocations, in a receipt whose name, a digest,
    binds it to its exact identity. Never store keys, text or file contents."""
    settings = context.settings
    identity = [settings.api, settings.services.get(engine), settings.key, context.environ.get("SE_SESSION_ID"), context.environ.get("SE_WORKSPACE_ID"), engine, intent]
    path = context.home / ".cache" / "superevolve" / "pending" / hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    try:
        if explicit is not None:
            message = explicit
        elif path.exists():
            message = path.read_text(encoding="ascii")
        else:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            # Publish only a complete identifier, even if two processes race to start.
            with tempfile.TemporaryDirectory(dir=path.parent) as work:
                candidate = Path(work) / "id"
                candidate.write_text(str(uuid4()), encoding="ascii")
                try:
                    path.hardlink_to(candidate)
                except FileExistsError:
                    message = path.read_text(encoding="ascii")
                else:
                    message = candidate.read_text(encoding="ascii")
    except OSError as error:
        raise CliError("delivery_id_unavailable", _("cannot save the retry id; pass {flag}").format(flag=flag), USAGE) from error
    try:
        yield message
    except CliError as error:
        if error.exit_code == UNAVAILABLE:
            raise
        try:
            forget(path, message)
        except CliError as cleanup:
            raise ExceptionGroup("delivery_and_cleanup_failed", [error, cleanup]) from error
        raise
    else:
        forget(path, message)


def forget(path: Path, message: str) -> None:
    try:
        if path.exists() and path.read_text(encoding="ascii") == message:
            path.unlink(missing_ok=True)
    except OSError as error:
        raise CliError("delivery_id_retained", _("the message was received, but the retry id on this computer could not be cleared"), USAGE,
                       extra={"message_id": message}) from error


async def post_once(context: Context, client: Client, route: str, request_id: str | None, *,
                    json: dict[str, Any], model: type, path: dict[str, str] | None = None) -> Any:
    """Keep the REST receipt key across a lost response, including a new CLI process."""
    with delivery(context, "molt", [route, path, json], request_id, flag="--request-id") as key:
        try:
            return await client.post(route, engine="molt", json=json, path=path, model=model, idempotency_key=key)
        except (ApiConnectionError, ApiError) as error:
            raise unanswered(error, _("no receipt came back; run the same command again with --request-id {key}").format(key=key), idempotency_key=key) from error

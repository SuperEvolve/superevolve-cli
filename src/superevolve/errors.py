"""The errors `se` reports and the exit codes it ends with.

Exit codes (stable; README.md lists them):
  0  done.
  1  done, and the result is a failure, printed on stdout: a check with a task that did not pass,
     an upload the service refused, a run or acceptance waited for that ended failed.
  2  the command line or a local file is wrong (`usage`, `invalid_input`), a local directory
     cannot be written (`tasks_unplaced`, `update_unwritable`), git is missing or cannot fetch the
     repository given (`git_unavailable`, `git_failed`), or what `se update` needs on this computer
     is missing or in the way (`installer_missing`, `se_not_on_path`, `update_unverified`).
  3  no address or key, a config that cannot be read, or a key the service does not know.
  4  the request was refused and its code says why: by the service, or by `se` itself where it
     must not act (`update_in_sandbox`).
  5  the service failed, did not answer, or cannot say which `se` it runs (`cli_version_unknown`),
     or an installer `se update` ran failed (`update_failed`); the same command may succeed later.
  6  a download does not match the digest it was served under, or what it holds cannot be used
     (`draft_invalid`).
 70  a fault in se itself.
130  interrupted (Ctrl+C); work already started in the cloud goes on.
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from typing import Any

from superevolve_sdk import ApiConnectionError, ApiError, IntegrityError

from .i18n import _

OK = 0
FAILED = 1
USAGE = 2
AUTH = 3
REFUSED = 4
UNAVAILABLE = 5
INTEGRITY = 6
BUG = 70
INTERRUPTED = 130


class CliError(Exception):
    """An error with a stable code, the exit code it ends `se` with, and what else it carries
    (`extra`, merged into the JSON error object)."""

    def __init__(self, code: str, message: str, exit_code: int, *, request_id: str | None = None, extra: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code
        self.request_id = request_id
        self.extra = extra or {}


def usage(message: str) -> CliError:
    return CliError("usage", message, USAGE)


def invalid_input(message: str) -> CliError:
    return CliError("invalid_input", message, USAGE)


def from_api(error: ApiError, **extra: Any) -> CliError:
    """A service's refusal or failure: its code (`http_<status>` for an engine's own body), its
    message, its request id, and the exit code its status calls for. A key the service no longer
    takes (`invalid_api_key`) says, in the reader's language, how to get one that works."""
    status = error.status
    if status == 401:
        exit_code = AUTH
    elif error.retryable or status is None or status >= 500:
        exit_code = UNAVAILABLE
    else:
        exit_code = REFUSED
    body_error = error.body.get("error") if isinstance(error.body, dict) else None
    if isinstance(body_error, dict):
        for field in ("invalid_tasks", "missing_parts"):
            if field in body_error:
                extra.setdefault(field, body_error[field])
    message = (_("the API key se sent no longer works (it was revoked, disabled or expired): run se login to sign in again; "
                 "if SE_KEY is set, se sends that key instead, so set it to a working key or unset it")
               if error.code == "invalid_api_key" else error.message)
    return CliError(error.code or f"http_{status}", message, exit_code, request_id=error.request_id, extra=extra)


def from_connection(error: ApiConnectionError) -> CliError:
    cause = error.__cause__
    return CliError("connection_failed", f"{error}{f' ({type(cause).__name__}: {cause})' if cause else ''}", UNAVAILABLE)


def from_integrity(error: IntegrityError) -> CliError:
    return CliError("digest_mismatch", str(error), INTEGRITY, extra={"expected": error.expected, "actual": error.actual})


def from_failure(error: ApiError | ApiConnectionError) -> CliError:
    """A service's refusal or failure (from_api), or no answer at all (from_connection)."""
    return from_api(error) if isinstance(error, ApiError) else from_connection(error)


def unanswered(error: ApiError | ApiConnectionError, hint: str, **extra: Any) -> CliError:
    """A request whose work may go on, or may have been received, though its answer did not come.
    When the service failed or did not answer (exit 5), the error also carries what going on needs
    (`extra`: the work's ids, a retry's id, the `resume` commands) and says how (`hint`); a refusal
    is reported as it is."""
    failure = from_failure(error)
    if failure.exit_code != UNAVAILABLE:
        return failure
    return CliError(failure.code, failure.message, UNAVAILABLE, request_id=failure.request_id, extra={**failure.extra, **extra, "hint": hint})


@contextlib.contextmanager
def while_waiting(hint: str, **more: Any) -> Iterator[None]:
    """Around a local wait for work that goes on in the cloud: past the SDK's patience, the error
    names the work and says how to watch it again (unanswered)."""
    try:
        yield
    except (ApiError, ApiConnectionError) as error:
        raise unanswered(error, hint, **more) from error

"""The errors the client raises: a service's refusal or failure, no answer, a wrong setup."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

import httpx

from ._contract import ERROR_CODES


def _retryable(code: str | None, status: int | None) -> bool:
    """As the contract's catalog says for a code it lists, by the status for one added later."""
    known = ERROR_CODES.get(code) if code is not None else None
    if known is not None:
        return known[1]
    return status in (429, 502, 503, 504)


class ApiError(Exception):
    """A service's refusal or failure.

    `code` is the contract's error code (one a client does not know is treated by its status), or
    None when the body is not the contract's Error (an engine's own 4xx in another shape), kept in
    `body`. `request_id` is the request's id, to quote when
    asking about it. `status` is the HTTP status; for a stream that ended with a `problem` event,
    the status the catalog gives its code (None for a code the catalog does not list yet).
    """

    def __init__(self, status: int | None, code: str | None, message: str, request_id: str | None, body: Any) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.request_id = request_id
        self.retryable = _retryable(code, status)
        self.body = body

    @classmethod
    def of(cls, response: httpx.Response) -> ApiError:
        """The error a response that is not a success stands for (its body already read)."""
        header = response.headers.get("x-request-id")
        text = response.text
        try:
            body: Any = json.loads(text)
        except ValueError:
            body = text  # Not JSON (a proxy's page, an empty body): kept as the text it is.
        error = body.get("error") if isinstance(body, dict) else None
        if isinstance(error, dict) and isinstance(error.get("code"), str) and isinstance(error.get("message"), str):
            return cls(response.status_code, error["code"], error["message"], error.get("request_id") or header, body)
        detail = f": {text[:300]}" if isinstance(body, str) and body else ""
        return cls(response.status_code, None, f"HTTP {response.status_code}{detail}", header, body)

    @classmethod
    def of_problem(cls, data: Mapping[str, Any]) -> ApiError:
        """A stream's last `problem` event (`{code, message}`): the reason it ended."""
        known = ERROR_CODES.get(data["code"])
        return cls(known[0] if known else None, data["code"], data["message"], None, dict(data))


def invalid_response(message: str, request_id: str | None, body: Any) -> ApiError:
    """A service's answer that does not match the contract (not JSON, a field missing or of another
    type, a stream event without its id): the service's fault, never the caller's, under one code
    and as a 502, which the same request may get past later."""
    return ApiError(502, "invalid_response", message, request_id, body)


class ApiConnectionError(Exception):
    """No answer at all: the network, DNS, TLS, or a connection cut before the response."""


class ConfigError(Exception):
    """The client was set up wrong (a service without a base URL): fixed in the caller's code."""


class IntegrityError(Exception):
    """A download whose bytes do not match the digest the service gave (`expected`, `actual`), or
    that came without the digest or version that says what it is (both None)."""

    def __init__(self, message: str, expected: str | None, actual: str | None) -> None:
        super().__init__(message)
        self.expected = expected
        self.actual = actual

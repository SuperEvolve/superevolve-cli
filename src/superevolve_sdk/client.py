"""The client: requests routed to each service by the contract, tried again when that is safe."""

from __future__ import annotations

import asyncio
import platform
import time
import uuid
from collections.abc import AsyncIterable, Callable, Mapping
from dataclasses import dataclass
from typing import Any, Literal, Protocol, TypeVar
from urllib.parse import quote

import httpx
from socksio.exceptions import SOCKSError

from ._contract import IDEMPOTENCY_KEYED, SERVICE_NAMES, SERVICES, Service
from .errors import ApiConnectionError, ApiError, ConfigError, invalid_response

SDK_VERSION = "0.0.0"
Engine = Literal["autobench", "molt"]
ENGINE_NAMES: tuple[Engine, ...] = ("autobench", "molt")
# The services whose own paths, outside the contract's /v1/, a caller may name with `engine`: the
# engines, and the platform (its sign-in routes under /api/auth, such as the device authorization grant).
Native = Literal["autobench", "molt", "platform"]
NATIVE_NAMES: tuple[Native, ...] = (*ENGINE_NAMES, "platform")


# What one try of a request came to: its service, method and route (`/v1/eval-runs/{run_id}`, never the
# values), the status (None when nothing answered), the seconds it took and the answer's request id.
Observer = Callable[[str, str, str, int | None, float, str | None], None]


class _Model(Protocol):
    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Any: ...


M = TypeVar("M", bound=_Model)


def parsed(model: type[M], data: Any, where: str, request_id: str | None) -> Any:
    """`data` as the contract's `model`; an answer that is not one is invalid_response."""
    try:
        return model.from_dict(data)
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise invalid_response(f"{where}: the answer does not match {model.__name__} ({type(error).__name__}: {error})", request_id, data) from error


@dataclass(frozen=True)
class Retry:
    """How often a request that may be repeated is tried, and the first wait between tries (seconds),
    doubled each time."""

    attempts: int = 3
    delay: float = 0.5


def _base_urls(base_url: str | None, services: Mapping[str, str]) -> dict[Service, str]:
    """Each service's origin or prefix, without a trailing slash, joined to paths as text."""
    chosen: dict[Service, str | None] = {}
    for service in SERVICE_NAMES:
        shared = f"{base_url.rstrip('/')}/{service}" if base_url is not None and service in ENGINE_NAMES else base_url
        chosen[service] = services.get(service, shared)
    missing = [service for service, base in chosen.items() if base is None]
    if missing:
        raise ConfigError(f"no base_url, and no address for {', '.join(missing)} in services")
    return {service: str(base).rstrip("/") for service, base in chosen.items()}


def user_agent(client: str) -> str:
    """The User-Agent of a caller named `client` (`se/0.3.0`): that name, then the system and machine
    it runs on (`se/0.3.0 (Darwin arm64)`), which a sign-in page shows as the program asking."""
    return f"{client} ({platform.system()} {platform.machine()})"


def _retry_after(response: httpx.Response) -> float | None:
    value = response.headers.get("retry-after")
    if value is None:
        return None
    try:
        seconds = float(value)
    except ValueError:
        return None  # An HTTP date: the client's own wait applies.
    return seconds if seconds >= 0 else None


class Client:
    """SuperEvolve's public API.

    `base_url` is where every service answers; `services` where one answers instead
    (`platform`, `eval`, `molt`, `autobench`, `sessions`: an origin, e.g. `https://eval.superevolve.ai`). Each service
    needs one of the two. `api_key` is sent as `Authorization: Bearer`. `session_id` is the hosted
    session the caller works in (a member sandbox's agent has it as `SE_SESSION_ID`), sent as
    `X-Session-Id`: the evaluations, evolutions and acceptances it starts show their results in that
    session when they end. Every request says who calls
    (`X-SE-Client`, `superevolve-py/<version>` unless `client` is set, and `User-Agent`, that name with
    the system and machine: user_agent). A read, a part of an upload
    and a create that takes an Idempotency-Key are tried again (`retry`) when nothing answers or the
    error is retryable; a create that takes the key gets one, the same on every try. A refusal, a
    401 (passed to `on_unauthenticated` first) and a cancellation are never tried again. `observe` is
    told of every try.
    """

    def __init__(
        self,
        *,
        base_url: str | None = None,
        services: Mapping[str, str] | None = None,
        api_key: str | None = None,
        session_id: str | None = None,
        workspace_id: str | None = None,
        client: str | None = None,
        retry: Retry = Retry(),
        timeout: float = 60.0,
        transport: httpx.AsyncBaseTransport | None = None,
        on_unauthenticated: Callable[[ApiError], None] | None = None,
        observe: Observer | None = None,
    ) -> None:
        self._bases = _base_urls(base_url, services or {})
        name = client or f"superevolve-py/{SDK_VERSION}"
        self._headers = {"x-se-client": name, "user-agent": user_agent(name)}
        if api_key is not None:
            self._headers["authorization"] = f"Bearer {api_key}"
        if workspace_id is not None:
            self._headers["x-workspace-id"] = workspace_id
        if session_id is not None:
            self._headers["x-session-id"] = session_id
        self._retry = retry
        self._on_unauthenticated = on_unauthenticated
        self._observe = observe
        self._http = httpx.AsyncClient(timeout=timeout, transport=transport)

    async def __aenter__(self) -> Client:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._http.aclose()

    def url(self, route: str, path: Mapping[str, Any] | None = None) -> str:
        """The URL of a route of the contract (`/v1/eval-runs/{run_id}`) with its path parameters."""
        service = SERVICES.get(route.split("/")[2] if route.count("/") >= 2 else "")
        if service is None:
            raise ValueError(f"{route} is not a path of the public contract")
        return self._bases[service] + self._expand(route, path)

    @staticmethod
    def _expand(route: str, path: Mapping[str, Any] | None) -> str:
        filled = route
        for name in [part[1:-1] for part in route.split("/") if part.startswith("{") and part.endswith("}")]:
            if path is None or name not in path:
                raise ValueError(f"{route} needs its {name}")
            if str(path[name]) in (".", ".."):
                raise ValueError(f"invalid path segment: {name}")
            filled = filled.replace(f"{{{name}}}", quote(str(path[name]), safe=""))
        return filled

    def engine_url(self, engine: Native, route: str, path: Mapping[str, Any] | None = None) -> str:
        """A service's native path: an engine's on its own origin or below its prefix at the shared
        entry, the platform's on the platform's address."""
        if engine not in NATIVE_NAMES or not route.startswith("/") or route.startswith("//"):
            raise ValueError("unknown engine or route")
        return self._bases[engine] + self._expand(route, path)

    async def send(
        self,
        method: str,
        route: str,
        *,
        path: Mapping[str, Any] | None = None,
        query: Mapping[str, Any] | None = None,
        json: Any = None,
        content: bytes | AsyncIterable[bytes] | None = None,
        content_type: str | None = None,
        headers: Mapping[str, str] | None = None,
        idempotency_key: str | None = None,
        stream: bool = False,
        engine: Native | None = None,
    ) -> httpx.Response:
        """The answer of a success; any other answer is raised as an ApiError. With `stream`, the
        body is not read: the caller reads it and closes the response."""
        method = method.upper()
        keyed = f"{method.lower()} {route}" in IDEMPOTENCY_KEYED
        sent = {"accept": "application/json", **self._headers}
        if keyed:
            sent["idempotency-key"] = idempotency_key or str(uuid.uuid4())
        if content is not None:
            sent["content-type"] = content_type or "application/octet-stream"
        sent.update(headers or {})
        params = {key: value for key, value in (query or {}).items() if value is not None}
        url = self.url(route, path) if engine is None else self.engine_url(engine, route, path)
        request = self._http.build_request(method, url, params=params, json=json, content=content, headers=sent)
        # A body read from a stream is read once, so a request that sends one is not repeated.
        # Replaying a conditional edit after losing its receipt could turn success into a false conflict.
        repeatable = (method == "GET" or (method == "PUT" and "if-match" not in request.headers) or keyed) and not isinstance(content, AsyncIterable)
        service = engine or SERVICES[route.split("/")[2]]
        attempt = 1
        while True:
            started = time.monotonic()
            try:
                response = await self._http.send(request, stream=stream)
            # A SOCKS proxy that cuts or garbles its handshake reply comes through httpcore as
            # socksio's own error, not an httpx one; either way nothing answered.
            except (httpx.TransportError, SOCKSError) as error:
                if self._observe is not None:
                    self._observe(service, method, route, None, time.monotonic() - started, None)
                if not repeatable or attempt >= self._retry.attempts:
                    raise ApiConnectionError(f"{method} {request.url}: no answer") from error
                await asyncio.sleep(self._retry.delay * 2 ** (attempt - 1))
                attempt += 1
                continue
            if self._observe is not None:
                self._observe(service, method, route, response.status_code, time.monotonic() - started, response.headers.get("x-request-id"))
            if response.is_success:
                return response
            await response.aread()
            error = ApiError.of(response)
            await response.aclose()
            if response.status_code == 401:
                if self._on_unauthenticated is not None:
                    self._on_unauthenticated(error)
                raise error
            if not repeatable or not error.retryable or attempt >= self._retry.attempts:
                raise error
            wait = _retry_after(response)
            await asyncio.sleep(wait if wait is not None else self._retry.delay * 2 ** (attempt - 1))
            attempt += 1

    async def request(self, method: str, route: str, *, model: type[M] | None = None, **options: Any) -> Any:
        """The JSON answer of a success (None when empty), or with `model` the model it parses into."""
        response = await self.send(method, route, **options)
        if not response.content:
            return None
        request_id = response.headers.get("x-request-id")
        try:
            data = response.json()
        except ValueError as error:
            raise invalid_response(f"{method.upper()} {route}: the answer is not JSON", request_id, response.text) from error
        return data if model is None else parsed(model, data, f"{method.upper()} {route}", request_id)

    async def get(self, route: str, *, model: type[M] | None = None, **options: Any) -> Any:
        return await self.request("GET", route, model=model, **options)

    async def post(self, route: str, *, model: type[M] | None = None, **options: Any) -> Any:
        return await self.request("POST", route, model=model, **options)

    async def put(self, route: str, *, model: type[M] | None = None, **options: Any) -> Any:
        return await self.request("PUT", route, model=model, **options)

    async def patch(self, route: str, *, model: type[M] | None = None, **options: Any) -> Any:
        return await self.request("PATCH", route, model=model, **options)

    async def delete(self, route: str, *, model: type[M] | None = None, **options: Any) -> Any:
        return await self.request("DELETE", route, model=model, **options)

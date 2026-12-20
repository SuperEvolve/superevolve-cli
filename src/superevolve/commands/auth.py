"""se login, se logout, se whoami, se credits: where the services answer and with which key, never
showing the key.

`se login` takes a key from --key (or stdin with --key -), else from SE_KEY; with neither it signs in
in the browser: the OAuth device authorization grant (RFC 8628) of the platform's sign-in service
(POST /api/auth/device/code, then /api/auth/device/token, client se-cli). The short-lived sign-in it
grants creates one personal API key (POST /v1/accounts/personal/api-keys), which is saved like a key
given by hand. `se logout` has the key revoke itself, then removes it from the config file."""

from __future__ import annotations

import argparse
import socket
import sys
import webbrowser
from dataclasses import replace
from typing import Any

from superevolve_sdk import ApiError, Client, models

from .. import text
from ..config import (
    HOSTED_API,
    HOSTED_CONSOLE,
    HOSTED_SERVICES,
    SERVICE_NAMES,
    Settings,
    flag_address,
    write_config,
)
from ..context import Context
from ..errors import AUTH, UNAVAILABLE, CliError, usage
from ..i18n import _
from ..output import Result, width

CLIENT_ID = "se-cli"
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"
# RFC 8628 3.5: a slow_down answer adds 5 seconds to the polling interval, for good.
SLOW_DOWN = 5
# The platform takes key names of up to 64 characters.
KEY_NAME_LIMIT = 64


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    login = subcommands.add_parser("login", parents=[common], help=_("sign in: in the browser, or with an API key; the key is checked and saved"), description=_(
        "Without a key, se prints a sign-in link and a code, opens the link in your browser when there is a screen, and waits until you "
        "approve; it then creates a personal API key for this computer. With --key, or SE_KEY in the environment, it checks that key instead. "
        "The address and the key are saved in ~/.config/superevolve/config.json (readable only by you). "
        "With no address set (--api, SE_API or the saved config), se signs in to the hosted SuperEvolve."))
    login.add_argument("--key", metavar="KEY", help=_("the API key; write - to read it from stdin, so it stays out of your shell history"))
    # For setting up a site of one's own (each service's address, the console's): hidden from --help.
    login.add_argument("--service", metavar="NAME=URL", action="append", default=[], help=argparse.SUPPRESS)
    login.add_argument("--console", metavar="URL", help=argparse.SUPPRESS)
    login.set_defaults(handler=login_command)
    logout = subcommands.add_parser("logout", parents=[common], help=_("sign out: the saved key revokes itself, then se removes it from the config file"))
    logout.set_defaults(handler=logout_command)
    whoami = subcommands.add_parser("whoami", parents=[common], help=_("show the account, the address, and where the key comes from (never the key)"))
    whoami.set_defaults(handler=whoami_command)
    credits = subcommands.add_parser("credits", parents=[common], help=_("show the account's credit balance"))
    credits.set_defaults(handler=credits_command)


def _services(pairs: list[str]) -> dict[str, str]:
    found: dict[str, str] = {}
    for pair in pairs:
        name, _sep, url = pair.partition("=")
        if name not in SERVICE_NAMES or not url:
            raise usage(_("--service {pair}: write it as <service>=<address>, where the service is one of {services}").format(pair=pair, services=", ".join(SERVICE_NAMES)))
        found[name] = flag_address(url, f"--service {name}=")
    return found


def _given_key(context: Context, args: argparse.Namespace) -> str | None:
    """The key --key gives (stdin with --key -), or None when there is none."""
    if args.key is None:
        return None
    key = context.stdin.readline().strip() if args.key == "-" else args.key
    if not key:
        raise usage(_("the API key is empty"))
    if any(char.isspace() for char in key):
        raise usage(_("the API key has a space or a line break in it: give the key alone"))
    return key


def has_display(environ: dict[str, str] | Any) -> bool:
    """Whether a browser opened here would show on a screen in front of the person: an X or Wayland
    display, or a Mac or Windows desktop not reached over SSH."""
    if environ.get("DISPLAY") or environ.get("WAYLAND_DISPLAY"):
        return True
    return sys.platform in ("darwin", "win32") and not environ.get("SSH_CONNECTION")


def _device_code(answer: Any) -> dict[str, Any]:
    """The device authorization answer (RFC 8628 3.2), checked at the boundary."""
    fields = {"device_code": str, "user_code": str, "verification_uri": str, "verification_uri_complete": str, "expires_in": int, "interval": int}
    if not isinstance(answer, dict) or any(not isinstance(answer.get(name), kind) or isinstance(answer.get(name), bool) for name, kind in fields.items()):
        raise CliError("invalid_response", _("the sign-in service's device code answer is incomplete"), UNAVAILABLE, extra={"fields": sorted(fields)})
    return answer


def _browser(context: Context, url: str) -> str:
    """Opens the sign-in page in a browser when there is a screen; says what happened, as the result
    reports it (a browser that cannot be opened leaves the link to open by hand)."""
    if not has_display(context.environ):
        return "no_display"
    try:
        return "opened" if context.browser(url) else "not_opened"
    except webbrowser.Error as error:
        return f"failed: {error}"


def _grant_error(error: ApiError) -> str | None:
    """The RFC 8628 error code of a token answer ({"error": "...", "error_description": "..."})."""
    body = error.body
    return body["error"] if error.code is None and isinstance(body, dict) and isinstance(body.get("error"), str) else None


async def _access_token(context: Context, client: Client, code: dict[str, Any]) -> str:
    """Polls the token endpoint at the interval it asks for until the person approves (RFC 8628 3.4, 3.5)."""
    interval, waited = code["interval"], 0
    while waited < code["expires_in"]:
        await context.sleep(interval)
        waited += interval
        try:
            token = await client.post("/api/auth/device/token", engine="platform",
                                      json={"grant_type": DEVICE_GRANT, "device_code": code["device_code"], "client_id": CLIENT_ID})
        except ApiError as error:
            grant = _grant_error(error)
            if grant == "authorization_pending":
                continue
            if grant == "slow_down":
                interval += SLOW_DOWN
                continue
            if grant == "access_denied":
                raise CliError("login_denied", _("the sign-in was denied in the browser; run se login again to start over"), AUTH) from error
            if grant == "expired_token":
                raise CliError("login_expired", _("the sign-in code expired before it was approved; run se login again for a new one"), AUTH) from error
            raise
        if not isinstance(token, dict) or not isinstance(token.get("access_token"), str) or not token["access_token"]:
            raise CliError("invalid_response", _("the sign-in service approved the sign-in but sent no access token"), UNAVAILABLE)
        return token["access_token"]
    raise CliError("login_expired", _("the sign-in code expired before it was approved; run se login again for a new one"), AUTH)


async def _device_login(context: Context, chosen: Settings) -> tuple[str, dict[str, Any]]:
    """A new personal key from a sign-in in the browser, and what the person was shown."""
    async with context.client(chosen, signed=False) as client:
        code = _device_code(await client.post("/api/auth/device/code", engine="platform", json={"client_id": CLIENT_ID}))
        browser = _browser(context, code["verification_uri_complete"])
        shown = {"verification_uri": code["verification_uri"], "verification_uri_complete": code["verification_uri_complete"],
                 "user_code": code["user_code"], "expires_in": code["expires_in"], "browser": browser}
        opened = _(" (opened in your browser)") if browser == "opened" else ""
        context.out.notice("login_code", _("To sign in, open {url} and enter the code {code}{opened}; waiting for you to approve…").format(
            url=code["verification_uri"], code=code["user_code"], opened=opened), **shown)
        access = await _access_token(context, client, code)
    context.out.secrets.append(access)
    async with context.client(replace(chosen, key=access)) as client:
        created = await client.post("/v1/accounts/personal/api-keys", json={"name": f"se · {socket.gethostname()}"[:KEY_NAME_LIMIT]})
    if not isinstance(created, dict) or not isinstance(created.get("key"), str) or not created["key"]:
        raise CliError("invalid_response", _("the platform created no API key for this sign-in"), UNAVAILABLE)
    context.out.secrets.append(created["key"])
    return created["key"], shown


async def login_command(context: Context, args: argparse.Namespace) -> Result:
    current = context.settings
    key = _given_key(context, args)
    from_env = key is None and current.key_from == "SE_KEY"
    # The hosted site is chosen only when no address of any kind is set, and only for a key this login
    # is given or creates: a key from SE_KEY never goes to a host nobody named.
    unset = current.api is None and not current.services and current.console is None and not args.service and not args.console
    hosted = unset and not from_env
    if current.api is None and not hosted:
        raise CliError("not_configured", _(
            "no address to sign in to: name the site with --api or SE_API, or unset SE_KEY to sign in to the hosted SuperEvolve"), AUTH)
    chosen = replace(
        current,
        api=HOSTED_API if hosted else current.api, api_from="se login" if hosted else current.api_from,
        services={**(HOSTED_SERVICES if hosted else {}), **current.services, **_services(args.service)},
        console=flag_address(args.console, "--console") if args.console else current.console or (HOSTED_CONSOLE if hosted else None),
    )
    device = None
    if key is None and not from_env:
        key, device = await _device_login(context, chosen)
    if key is not None:
        context.out.secrets.append(key)
        chosen = replace(chosen, key=key, key_from="se login" if device is not None else "--key")
    async with context.client(chosen) as client:
        account = await client.get("/v1/accounts/current", model=models.Account)
    saved = {**current.file, "api": chosen.api, "key": chosen.key}
    if chosen.services:
        saved["services"] = chosen.services
    if chosen.console:
        saved["console"] = chosen.console
    write_config(current.path, saved)
    data = {"account": account.to_dict(), "api": chosen.api, "services": chosen.services, "console": chosen.console, "config": str(current.path),
            "key_from": "device" if device is not None else "SE_KEY" if from_env else "--key", **({"device": device} if device is not None else {})}
    return Result(data=data, lines=[
        _("✓ Logged in to {api} as {name}").format(api=chosen.api, name=account.name),
        _("  Saved in {path} (readable only by you)").format(path=current.path),
    ], brief=account.name)


async def logout_command(context: Context, args: argparse.Namespace) -> Result:
    settings = context.settings
    if settings.key is None:
        return Result(data={"revoked": False, "removed": False}, lines=[_("Not logged in: no key is saved in {path}, and SE_KEY is not set").format(path=settings.path)], brief="")
    revoked = "revoked"
    try:
        async with context.client() as client:
            await client.delete("/v1/accounts/current/api-keys/self")
    except ApiError as error:
        # 401 (invalid_api_key): the key was revoked or expired already. Anything else, such as 403
        # forbidden for a member's or a sandbox's key, keeps the key and fails.
        if error.status != 401:
            raise
        revoked = "already_invalid"
    saved_here = settings.key_from == str(settings.path)
    if saved_here:
        write_config(settings.path, {name: value for name, value in settings.file.items() if name != "key"})
        line = (_("Logged out: the key was revoked and removed from {path}") if revoked == "revoked"
                else _("Logged out: the service no longer accepted the key (it was already revoked or expired); removed it from {path}"))
    else:
        line = (_("The key in SE_KEY was revoked; unset SE_KEY on this computer") if revoked == "revoked"
                else _("The service no longer accepted the key in SE_KEY (it was already revoked or expired); unset SE_KEY on this computer"))
    return Result(data={"revoked": revoked, "removed": saved_here, "key_from": settings.key_from, "config": str(settings.path)},
                  lines=[line.format(path=settings.path)], brief=revoked)


def aligned(rows: list[tuple[str, str]]) -> list[str]:
    """Label and value rows, the values in one column however wide the labels are in this language."""
    pad = max(width(label) for label, _value in rows)
    return [label + " " * (pad - width(label)) + "  " + value for label, value in rows]


async def whoami_command(context: Context, args: argparse.Namespace) -> Result:
    settings = context.settings
    async with context.client() as client:
        account = await client.get("/v1/accounts/current", model=models.Account)
    rows = [(_("Account"), account.name), (_("Address"), _("{api} (from {source})").format(api=settings.api, source=settings.api_from)),
            *[(f"  {service}", url) for service, url in settings.services.items()], (_("Key"), _("from {source}").format(source=settings.key_from))]
    return Result(
        data={"account": account.to_dict(), "api": settings.api, "api_from": settings.api_from, "services": settings.services,
              "key_from": settings.key_from, "console": settings.console},
        lines=aligned(rows), brief=account.name,
    )


async def credits_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        balance = await client.get("/v1/credits/balance", model=models.CreditBalance)
    amount = text.credits(balance.available_micro_credits / 1_000_000)
    lines = [_("Available: {amount}").format(amount=amount)]
    if balance.available_micro_credits < 0:
        lines.append(_("Usage ran past the balance; the next top-up pays it back first"))
    return Result(data=balance.to_dict(), lines=lines, brief=str(balance.available_micro_credits))

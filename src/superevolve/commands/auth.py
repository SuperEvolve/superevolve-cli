"""se login, se logout, se whoami, se credits: where the services answer and with which key, never
showing the key.

`se login` takes a key from --key (or stdin with --key -), else checks the key there is (SE_KEY, or the
one it saved before); with none, or a saved one the service no longer accepts, it signs in in the
browser: the OAuth device authorization grant (RFC 8628) of the platform's sign-in service
(POST /api/auth/device/code, then /api/auth/device/token, client se-cli). The short-lived sign-in it
grants creates one personal API key (POST /v1/accounts/personal/api-keys), which is saved like a key
given by hand. `se login --site` signs in at the site a console page belongs to: the page opens there,
where the person is already signed in, and every address saved is the one that site gives with the key,
so nothing of another site saved before stays. `se logout` has the saved key revoke itself at the saved address, then removes it from
the config file; a key in SE_KEY is not se's to revoke."""

from __future__ import annotations

import argparse
import socket
import sys
import webbrowser
from dataclasses import replace
from typing import Any
from urllib.parse import urlsplit

from superevolve_sdk import ApiError, Client, models

from .. import text
from ..config import (
    HOSTED_API,
    HOSTED_CONSOLE,
    HOSTED_SERVICES,
    SERVICE_ENV,
    SERVICE_NAMES,
    Settings,
    flag_address,
    invalid,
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
    login.add_argument("--site", metavar="URL", help=_("sign in at this SuperEvolve website, the address of its console such as https://www.superevolve.ai, and use its services from now on"))
    # For setting up a site of one's own (each service's address, the console's): hidden from --help.
    login.add_argument("--service", metavar="NAME=URL", action="append", default=[], help=argparse.SUPPRESS)
    login.add_argument("--console", metavar="URL", help=argparse.SUPPRESS)
    login.set_defaults(handler=login_command)
    logout = subcommands.add_parser("logout", parents=[common], help=_("sign out: the saved key revokes itself, then se removes it from the config file"))
    logout.set_defaults(handler=logout_command)
    identity_help = _("show the account, the address, and where the key comes from (never the key)")
    whoami = subcommands.add_parser("whoami", parents=[common], help=identity_help)
    whoami.set_defaults(handler=whoami_command)
    auth = subcommands.add_parser("auth", parents=[common], help=identity_help)
    identity = auth.add_subparsers(required=True).add_parser("whoami", parents=[common], help="se whoami")
    identity.set_defaults(handler=whoami_command)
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
    """The device authorization answer (RFC 8628 3.2), checked at the boundary: every field, times
    of a second or more, and pages on the web (a browser is pointed at one)."""
    fields = {"device_code": str, "user_code": str, "verification_uri": str, "verification_uri_complete": str, "expires_in": int, "interval": int}
    if (not isinstance(answer, dict) or any(not isinstance(answer.get(name), kind) or isinstance(answer.get(name), bool) for name, kind in fields.items())
            or answer["expires_in"] < 1 or answer["interval"] < 1
            or not all(answer[name].startswith(("https://", "http://")) for name in ("verification_uri", "verification_uri_complete"))):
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
    """The OAuth error code of a sign-in service answer ({"error": "...", "error_description": "..."})."""
    body = error.body
    return body["error"] if error.code is None and isinstance(body, dict) and isinstance(body.get("error"), str) else None


def _refused(error: ApiError, grant: str) -> CliError:
    """An OAuth error the sign-in does not wait out (invalid_request, invalid_client, ...), with the
    service's own description when it gives one (RFC 6749 5.2 makes it optional)."""
    description = error.body.get("error_description")
    said = description if isinstance(description, str) and description else grant
    return CliError("login_failed", _("the sign-in service refused the sign-in ({error}): {description}").format(error=grant, description=said), AUTH,
                    extra={"oauth_error": grant})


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
            if grant is not None:
                raise _refused(error, grant) from error
            raise
        if not isinstance(token, dict) or not isinstance(token.get("access_token"), str) or not token["access_token"]:
            raise CliError("invalid_response", _("the sign-in service approved the sign-in but sent no access token"), UNAVAILABLE)
        return token["access_token"]
    raise CliError("login_expired", _("the sign-in code expired before it was approved; run se login again for a new one"), AUTH)


def _on_site(site: str, page: str) -> str:
    """The sign-in page on the site itself: one site may answer at several hosts, and the person is
    signed in at the one they named."""
    parts = urlsplit(page)
    return f"{site}{parts.path}" + (f"?{parts.query}" if parts.query else "")


async def _device_login(context: Context, chosen: Settings, site: str | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """The platform's answer to creating a personal key after a sign-in in the browser (the key, and
    the email of the person who approved it), and what the person was shown. At a `site`, its console
    passes the requests on to the platform."""
    async with context.client(chosen, signed=False) as client:
        try:
            answer = await client.post("/api/auth/device/code", engine="platform", json={"client_id": CLIENT_ID})
        except ApiError as error:
            grant = _grant_error(error)
            if grant is None:
                raise
            raise _refused(error, grant) from error
        code = _device_code(answer)
        if site is not None:
            code = {**code, **{name: _on_site(site, code[name]) for name in ("verification_uri", "verification_uri_complete")}}
        browser = _browser(context, code["verification_uri_complete"])
        shown = {"verification_uri": code["verification_uri"], "verification_uri_complete": code["verification_uri_complete"],
                 "user_code": code["user_code"], "expires_in": code["expires_in"], "browser": browser}
        # The link carries the code; the code is shown too, to compare with the one on the page.
        say = (_("the sign-in page is open in your browser. Check that it shows the code {code}, then approve.\n  {url}") if browser == "opened"
               else _("open this page to sign in. Check that it shows the code {code}, then approve.\n  {url}"))
        context.out.notice("login_code", say.format(code=code["user_code"], url=code["verification_uri_complete"]), **shown)
        access = await _access_token(context, client, code)
    context.out.secrets.append(access)
    async with context.client(replace(chosen, key=access)) as client:
        created = await client.post(f"{'/api/platform' if site is not None else ''}/v1/accounts/personal/api-keys", engine="platform", json={"name": f"se · {socket.gethostname()}"[:KEY_NAME_LIMIT]})
    user = created.get("user") if isinstance(created, dict) else None
    if (not isinstance(created, dict) or not isinstance(created.get("key"), str) or not created["key"]
            or not isinstance(user, dict) or not isinstance(user.get("email"), str) or not user["email"]):
        raise CliError("invalid_response", _("the platform's answer to creating this sign-in's API key is incomplete"), UNAVAILABLE,
                       extra={"fields": ["key", "user.email"]})
    context.out.secrets.append(created["key"])
    return created, shown


def _site(value: str) -> str:
    site = flag_address(value, "--site")
    parts = urlsplit(site)
    if site != f"{parts.scheme}://{parts.netloc}" or "@" in parts.netloc:
        raise usage(_("--site {value}: give the website's address alone, such as https://www.superevolve.ai").format(value=value))
    return site


def _site_settings(current: Settings, site: str, created: dict[str, Any]) -> Settings:
    """Where the site's services answer, as it says with the key it creates, and that key."""
    given = created.get("cli_env")
    names = {"SE_API": "api", **{SERVICE_ENV[service]: service for service in ("eval", "autobench", "molt")}}
    if not isinstance(given, dict) or any(not isinstance(given.get(name), str) or not given[name].startswith(("https://", "http://")) for name in names):
        raise CliError("invalid_response", _("the site did not say where its services answer"), UNAVAILABLE, extra={"fields": sorted(names)})
    found = {field: given[name].rstrip("/") for name, field in names.items()}
    return replace(current, api=found.pop("api"), api_from="se login", key=created["key"], key_from="se login",
                   services={**found, "sessions": f"{site}/api/flame"}, console=site)


async def _site_login(context: Context, args: argparse.Namespace) -> Result:
    """Signs in at the site --site names. A key saved from that same site is kept while it works; a
    key from any other site is never sent there."""
    site, current = _site(args.site), context.settings
    if args.key is not None or context.api_flag or args.service or args.console:
        raise usage(_("--site finds the addresses and the key itself: leave out --key, --api, --service and --console"))
    # These win over the config file, so after the sign-in se would still use them.
    overriding = [name for name in ("SE_KEY", "SE_API", *SERVICE_ENV.values()) if context.environ.get(name)]
    if overriding:
        raise usage(_("unset {names} first: se uses the environment before what --site saves").format(names=", ".join(overriding)))
    rejected = False
    if current.console == site and current.api is not None and current.key is not None:
        try:
            return _signed_in(current, await _account(context, current))
        except ApiError as error:
            if error.status != 401:
                raise
            rejected = True
    created, device = await _device_login(context, replace(current, api=site, key=None, services={}, console=site), site)
    chosen = _site_settings(current, site, created)
    return _signed_in(chosen, await _account(context, chosen), device=device, email=created["user"]["email"], rejected=rejected)


async def login_command(context: Context, args: argparse.Namespace) -> Result:
    if args.site is not None:
        return await _site_login(context, args)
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
    device, email, account, rejected = None, None, None, False
    if key is None and current.key is not None:
        # The key there is (SE_KEY, or the one saved before) is checked, as in 0.2. A saved key the
        # service no longer accepts (401) is replaced by a sign-in in the browser, and the result says so.
        try:
            account = await _account(context, chosen)
        except ApiError as error:
            if from_env or error.status != 401:
                raise
            rejected = True
    if account is None:
        if key is None:
            created, device = await _device_login(context, chosen)
            key, email = created["key"], created["user"]["email"]
        context.out.secrets.append(key)
        chosen = replace(chosen, key=key, key_from="se login" if device is not None else "--key")
        account = await _account(context, chosen)
    key_from = "--key" if device is None and key is not None else "SE_KEY" if from_env else "config"
    return _signed_in(chosen, account, device=device, email=email, rejected=rejected, key_from=key_from)


def _signed_in(chosen: Settings, account: models.Account, *, device: dict[str, Any] | None = None, email: str | None = None,
               rejected: bool = False, key_from: str = "config") -> Result:
    """Saves the settings signed in with, and says as whom and where."""
    saved = {**chosen.file, "api": chosen.api, "key": chosen.key}
    if chosen.services:
        saved["services"] = chosen.services
    if chosen.console:
        saved["console"] = chosen.console
    # Keep a valid private config's modification time stable for the local agent watcher.
    if saved != chosen.file or chosen.path.stat().st_mode & 0o077:
        write_config(chosen.path, saved)
    data = {"account": account.to_dict(), "api": chosen.api, "services": chosen.services, "console": chosen.console, "config": str(chosen.path),
            "key_from": "device" if device is not None else key_from, "saved_key_rejected": rejected,
            **({"device": device, "user": {"email": email}} if device is not None else {})}
    lines = [_("The saved key was no longer accepted; signed in again with a new key")] if rejected else []
    # After a sign-in in the browser, who approved it comes first: someone whose code another person
    # approved sees an email that is not theirs.
    lines += [_("✓ Signed in as {email} (account {name}) at {api}").format(email=email, name=account.name, api=chosen.api) if device is not None
              else _("✓ Logged in to {api} as {name}").format(api=chosen.api, name=account.name),
              _("  Saved in {path} (readable only by you)").format(path=chosen.path)]
    return Result(data=data, lines=lines, brief=account.name)


async def _account(context: Context, settings: Settings) -> models.Account:
    async with context.client(settings) as client:
        return await client.get("/v1/accounts/current", model=models.Account)


async def logout_command(context: Context, args: argparse.Namespace) -> Result:
    """Revokes the key se login saved, at the address it saved it with (never another site SE_API
    names), then removes it from the config file."""
    settings = context.settings
    file, path = settings.file, settings.path
    still = [_("SE_KEY is still set on this computer, and se uses that key until you unset it")] if settings.key_from == "SE_KEY" else []
    if "key" not in file:
        return Result(data={"revoked": False, "removed": False, "config": str(path), "se_key_set": bool(still)},
                      lines=[_("Not logged in: no key is saved in {path}").format(path=path), *still], brief="")
    if "api" not in file:
        raise invalid(str(path), _("it has a key but no api, so se cannot tell where the key is from: delete the key from it, or run se login again"))
    saved = replace(settings, api=file["api"], api_from=str(path), key=file["key"], key_from=str(path), services={})
    revoked = "revoked"
    try:
        async with context.client(saved) as client:
            await client.delete("/v1/accounts/current/api-keys/self")
    except ApiError as error:
        # 401 (invalid_api_key): the key was revoked or expired already. Anything else, such as 403
        # forbidden for a member's or a sandbox's key, keeps the key and fails.
        if error.status != 401:
            raise
        revoked = "already_invalid"
    write_config(path, {name: value for name, value in file.items() if name != "key"})
    line = (_("Logged out: the key was revoked and removed from {path}") if revoked == "revoked"
            else _("Logged out: the service no longer accepted the key (it was already revoked or expired); removed it from {path}"))
    return Result(data={"revoked": revoked, "removed": True, "config": str(path), "se_key_set": bool(still)},
                  lines=[line.format(path=path), *still], brief=revoked)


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

"""se login, se whoami: where the services answer and with which key, never showing the key."""

from __future__ import annotations

import argparse
import getpass
from dataclasses import replace

from superevolve_sdk import models

from ..config import HOSTED_API, HOSTED_CONSOLE, HOSTED_SERVICES, SERVICE_NAMES, Settings, flag_address, write_config
from ..context import Context
from ..errors import AUTH, CliError, usage
from ..i18n import _
from ..output import Result


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    login = subcommands.add_parser("login", parents=[common], help=_("sign in: check an API key with the service and save it"), description=_(
        "Checks that the key can read its account, then saves the address and the key in "
        "~/.config/superevolve/config.json (readable only by you). At a terminal, se asks for the key without showing it. "
        "What is not given comes from the environment (SE_API, SE_KEY), then from the saved config; "
        "with no address anywhere, se signs in to the hosted SuperEvolve."))
    login.add_argument("--key", metavar="KEY", help=_("the API key; write - to read it from stdin, so it stays out of your shell history"))
    login.add_argument("--service", metavar="NAME=URL", action="append", default=[],
                       help=_("one service's own address ({services}); may be given more than once").format(services=", ".join(SERVICE_NAMES)))
    login.add_argument("--console", metavar="URL", help=_(
        "the console's web address: for what this key cannot do and a member must do in the console "
        "(a sandbox key cannot approve an acceptance, for one), se prints a link to it"))
    login.set_defaults(handler=login_command)
    whoami = subcommands.add_parser("whoami", parents=[common], help=_("show the account, the address, and where the key comes from (never the key)"))
    whoami.set_defaults(handler=whoami_command)


def _services(pairs: list[str]) -> dict[str, str]:
    found: dict[str, str] = {}
    for pair in pairs:
        name, _sep, url = pair.partition("=")
        if name not in SERVICE_NAMES or not url:
            raise usage(_("--service {pair}: write it as <service>=<address>, where the service is one of {services}").format(pair=pair, services=", ".join(SERVICE_NAMES)))
        found[name] = flag_address(url, f"--service {name}=")
    return found


def _given_key(context: Context, args: argparse.Namespace, current: Settings, console: str | None) -> str | None:
    """The key this login is given: --key, or stdin with --key -, typed without echo when stdin is
    a terminal (with --key -, or with no key saved or in SE_KEY). None keeps the key there is."""
    typed = context.stdin.isatty() and (args.key == "-" or (args.key is None and current.key is None))
    if typed:
        if console is not None:
            context.out.progress(_("Create an API key at {url}").format(url=f"{console}/console/settings?tab=keys"))
        try:
            key = getpass.getpass(_("Paste your API key (it won't be shown): "), stream=context.out.stderr).strip()
        except EOFError:  # Ctrl-D at the prompt: nothing was typed
            key = ""
    elif args.key is not None:
        key = context.stdin.readline().strip() if args.key == "-" else args.key
    elif current.key is None:
        raise CliError("not_configured", _("no API key: give it with --key - (read from stdin) or set SE_KEY"), AUTH)
    else:
        return None
    if not key:
        raise usage(_("the API key is empty"))
    if any(char.isspace() for char in key):
        raise usage(_("the API key has a space or a line break in it: paste the key alone"))
    return key


async def login_command(context: Context, args: argparse.Namespace) -> Result:
    current = context.settings
    # The hosted site is chosen only when no address of any kind is set, and only for a key given to
    # this login: a key from SE_KEY or an old config never goes to a host nobody named.
    unset = current.api is None and not current.services and current.console is None and not args.service and not args.console
    console = flag_address(args.console, "--console") if args.console else current.console or (HOSTED_CONSOLE if unset else None)
    key = _given_key(context, args, current, console)
    hosted = unset and key is not None
    if current.api is None and not hosted:
        raise CliError("not_configured", _(
            "no address to sign in to: name the site with --api, or give the key to se login itself "
            "(--key, or typed at a terminal) to sign in to the hosted SuperEvolve"), AUTH)
    chosen = replace(
        current,
        api=HOSTED_API if hosted else current.api, api_from="se login" if hosted else current.api_from,
        key=key or current.key, key_from="--key" if key else current.key_from,
        services={**(HOSTED_SERVICES if hosted else {}), **current.services, **_services(args.service)},
        console=console,
    )
    if key:
        context.out.secrets.append(key)
    async with context.client(chosen) as client:
        account = await client.get("/v1/accounts/current", model=models.Account)
    saved = {**current.file, "api": chosen.api, "key": chosen.key}
    if chosen.services:
        saved["services"] = chosen.services
    if chosen.console:
        saved["console"] = chosen.console
    write_config(current.path, saved)
    return Result(
        data={"account": account.to_dict(), "api": chosen.api, "services": chosen.services, "console": chosen.console, "config": str(current.path)},
        lines=[
            _("✓ Logged in to {api} as {name} ({slug})").format(api=chosen.api, name=account.name, slug=account.slug),
            _("  Saved in {path} (readable only by you)").format(path=current.path),
        ],
        brief=account.account_id,
    )


async def whoami_command(context: Context, args: argparse.Namespace) -> Result:
    settings = context.settings
    async with context.client() as client:
        account = await client.get("/v1/accounts/current", model=models.Account)
    lines = [
        _("Account  {name} ({slug}, {account_id})").format(name=account.name, slug=account.slug, account_id=account.account_id),
        _("Address  {api} (from {source})").format(api=settings.api, source=settings.api_from),
        *[_("  {service}  {url}").format(service=service, url=url) for service, url in settings.services.items()],
        _("Key      from {source}").format(source=settings.key_from),
    ]
    return Result(
        data={"account": account.to_dict(), "api": settings.api, "api_from": settings.api_from, "services": settings.services,
              "key_from": settings.key_from, "console": settings.console},
        lines=lines, brief=account.account_id,
    )

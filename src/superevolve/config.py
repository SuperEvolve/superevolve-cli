"""Where `se` finds its address and key: a flag, then the environment, then the config file.

The file is `~/.config/superevolve/config.json` (as the guides say), written by `se login` with
mode 0600 in a 0700 directory:

    {"api": "<address>", "key": "<key>", "services": {"eval": "<address>"}, "console": "<address>"}

`api` is where every service answers, `services` where one answers instead (platform, eval,
molt, autobench, sessions), `console` the website whose console links `se` prints. The environment's
`SE_API`, `SE_KEY`, `SE_<SERVICE>_API` and `SE_CONSOLE` win over the file, and `--api` over both;
an empty variable counts as unset. Fields of the file `se` does not know are kept as they are.
"""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from superevolve_sdk import SERVICE_NAMES

from .errors import AUTH, CliError, usage
from .i18n import _

CONFIG_FILE = Path(".config") / "superevolve" / "config.json"
# The hosted SuperEvolve: where `se login` signs in when no address of any kind is set and the key
# is given to that login itself. It is written into the config file, like any other address. The
# console is the site's origin, as the console's own key page gives SE_CONSOLE.
HOSTED_API = "https://platform.superevolve.ai"
HOSTED_SERVICES = {
    "eval": "https://eval.superevolve.ai", "autobench": "https://www.superevolve.ai/autobench",
    "molt": "https://www.superevolve.ai/molt", "sessions": "https://www.superevolve.ai/api/flame",
}
HOSTED_CONSOLE = "https://www.superevolve.ai"
SERVICE_ENV = {service: f"SE_{service.upper()}_API" for service in SERVICE_NAMES}


@dataclass(frozen=True)
class Settings:
    """What a command calls the services with, and where each value came from (a flag, a variable's
    name, or the file's path), so that `se whoami` can say so without showing the key."""

    path: Path
    file: dict[str, Any]
    api: str | None = None
    api_from: str | None = None
    key: str | None = None
    key_from: str | None = None
    services: dict[str, str] = field(default_factory=dict)
    console: str | None = None


def invalid(where: str, message: str) -> CliError:
    return CliError("config_invalid", f"{where}: {message}", AUTH)


def address(value: str, where: str) -> str:
    """An address from the environment or the config file; a wrong one is the config's fault."""
    if not value.startswith(("http://", "https://")):
        raise invalid(where, _("{value} is not an http or https address").format(value=repr(value)))
    return value.rstrip("/")


def flag_address(value: str, flag: str) -> str:
    """An address the command line gives; a wrong one is a usage error."""
    if not value.startswith(("http://", "https://")):
        raise usage(_("{flag} {value}: the address must start with http:// or https://").format(flag=flag, value=value))
    return value.rstrip("/")


def read_config(path: Path) -> dict[str, Any]:
    """The config file as its fields, checked: {} when there is none."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, NotADirectoryError):
        return {}
    except OSError as error:  # An agent's sandbox may keep its commands from the file.
        raise invalid(str(path), _("cannot be read ({error})").format(error=error)) from error
    except (ValueError, UnicodeDecodeError) as error:
        raise invalid(str(path), _("not JSON ({error})").format(error=error)) from error
    if not isinstance(data, dict):
        raise invalid(str(path), _("not a JSON object"))
    for name in ("api", "key", "console"):
        if name in data and not isinstance(data[name], str):
            raise invalid(str(path), _("{name} is not a string").format(name=name))
    for name in ("api", "console"):
        if name in data:
            address(data[name], f"{path} ({name})")
    services = data.get("services", {})
    if not isinstance(services, dict):
        raise invalid(str(path), _("services is not an object"))
    for service, url in services.items():
        if service not in SERVICE_NAMES:
            raise invalid(str(path), _("services names {service}; the services are {services}").format(service=repr(service), services=", ".join(SERVICE_NAMES)))
        if not isinstance(url, str):
            raise invalid(str(path), _("services.{service} is not a string").format(service=service))
        address(url, f"{path} (services.{service})")
    return data


def write_config(path: Path, data: dict[str, Any]) -> None:
    """Writes the file whole (through a temporary file beside it, named for this write alone, as two
    se at once write the version note), readable by its owner only."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor, partial = tempfile.mkstemp(dir=path.parent, prefix=f"{path.name}.", suffix=".tmp")
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
        file.write("\n")
    os.replace(partial, path)


def _first(*choices: tuple[str | None, str]) -> tuple[str | None, str | None]:
    for value, source in choices:
        if value:
            return value, source
    return None, None


def resolve(home: Path, environ: Mapping[str, str], api_flag: str | None) -> Settings:
    path = home / CONFIG_FILE
    file = read_config(path)
    api, api_from = _first((flag_address(api_flag, "--api") if api_flag else None, "--api"), (environ.get("SE_API"), "SE_API"), (file.get("api"), str(path)))
    key, key_from = _first((environ.get("SE_KEY"), "SE_KEY"), (file.get("key"), str(path)))
    services: dict[str, str] = {}
    for service in SERVICE_NAMES:
        url, source = _first((environ.get(SERVICE_ENV[service]), SERVICE_ENV[service]), (file.get("services", {}).get(service), str(path)))
        if url is not None and source is not None:
            services[service] = address(url, source)
    console, console_from = _first((environ.get("SE_CONSOLE"), "SE_CONSOLE"), (file.get("console"), str(path)))
    return Settings(
        path=path, file=file,
        api=address(api, api_from) if api is not None and api_from is not None else None, api_from=api_from,
        key=key, key_from=key_from, services=services,
        console=address(console, console_from) if console is not None and console_from is not None else None,
    )

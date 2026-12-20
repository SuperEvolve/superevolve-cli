"""se doctor: whether se can work from here, one check at a time, each passing or failing with what to do.

The checks: the config file reads; an address and a key are set; the key is valid (the platform
answers with its account); each service se calls answers (eval, molt, autobench); the workspace se
acts in exists; git is on PATH (Git imports need it); and the version of se. Exits 1 when any fails."""

from __future__ import annotations

import argparse
import shutil
import subprocess
from dataclasses import dataclass

from superevolve_sdk import ApiConnectionError, ApiError, Client, models

from .. import __version__
from ..config import Settings
from ..context import Context
from ..errors import FAILED, CliError
from ..i18n import _
from ..output import Result, Table

# A cheap read each service answers to an account key.
SERVICE_READS = (("eval", "/v1/runtimes", None), ("molt", "/v1/scenarios", "molt"), ("autobench", "/v1/jobs", "autobench"))


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    detail: str

    def to_dict(self) -> dict[str, object]:
        return {"check": self.name, "status": "pass" if self.passed else "fail", "detail": self.detail}


def register(subcommands: argparse._SubParsersAction, common: argparse.ArgumentParser) -> None:
    doctor = subcommands.add_parser("doctor", parents=[common], help=_(
        "check that se can work from here: config, address and key, the key's validity, each service, the workspace, git, the version"))
    doctor.set_defaults(handler=doctor_command)


def _failure(error: ApiError | ApiConnectionError) -> str:
    if isinstance(error, ApiConnectionError):
        return _("no answer ({error})").format(error=error)
    return _("answered {status} {code}: {message}").format(status=error.status, code=error.code or "-", message=error.message)


def _settings(context: Context) -> tuple[Settings | None, list[Check]]:
    try:
        settings = context.settings
    except CliError as error:
        return None, [Check("config", False, error.message)]
    config = (Check("config", True, str(settings.path)) if settings.path.exists()
              else Check("config", True, _("no config file at {path}; the environment gives the address and the key").format(path=settings.path)))
    address = (Check("address", True, _("{api} (from {source})").format(api=settings.api, source=settings.api_from)) if settings.api is not None
               else Check("address", False, _("no address: run se login, or set SE_API")))
    key = (Check("key", True, _("from {source}").format(source=settings.key_from)) if settings.key is not None
           else Check("key", False, _("no API key: run se login, or set SE_KEY")))
    return settings, [config, address, key]


async def _online(context: Context, client: Client) -> list[Check]:
    checks = []
    try:
        account = await client.get("/v1/accounts/current", model=models.Account)
        checks.append(Check("key_valid", True, _("account {name}").format(name=account.name)))
    except (ApiError, ApiConnectionError) as error:
        hint = _("; sign in again with se login") if isinstance(error, ApiError) and error.code == "unauthenticated" else ""
        return [Check("key_valid", False, _failure(error) + hint)]
    for service, route, engine in SERVICE_READS:
        try:
            await client.get(route, engine=engine) if engine else await client.get(route)
            checks.append(Check(f"service:{service}", True, _("answers")))
        except (ApiError, ApiConnectionError) as error:
            checks.append(Check(f"service:{service}", False, _failure(error)))
    try:
        listed = await client.get("/v1/workspaces", model=models.ListWorkspacesResponse200)
    except (ApiError, ApiConnectionError) as error:
        return [*checks, Check("workspace", False, _failure(error))]
    chosen = context.environ.get("SE_WORKSPACE_ID")
    found = next((w for w in listed.workspaces if (w.workspace_id == chosen if chosen else w.is_default)), None)
    if found is None:
        detail = (_("SE_WORKSPACE_ID or --workspace names {id}, which is not a workspace of this account (se workspace list)").format(id=chosen) if chosen
                  else _("the account has no default workspace"))
        return [*checks, Check("workspace", False, detail)]
    shown = _("{name} ({id}), the default").format(name=found.name, id=found.workspace_id) if found.is_default else f"{found.name} ({found.workspace_id})"
    return [*checks, Check("workspace", True, shown)]


def _git(context: Context) -> Check:
    found = shutil.which("git", path=context.environ.get("PATH"))
    if found is None:
        return Check("git", False, _("git is not on PATH: se benchmark import|sync and se agent import|sync need it"))
    ran = subprocess.run([found, "--version"], capture_output=True, text=True, check=False)
    if ran.returncode != 0:
        return Check("git", False, _("{path} --version exited with {code}: {output}").format(path=found, code=ran.returncode, output=(ran.stderr or ran.stdout).strip()))
    return Check("git", True, ran.stdout.strip())


async def doctor_command(context: Context, args: argparse.Namespace) -> Result:
    settings, checks = _settings(context)
    if settings is not None and settings.api is not None and settings.key is not None:
        async with context.client() as client:
            checks += await _online(context, client)
    else:
        checks.append(Check("key_valid", False, _("not checked: it needs an address and a key")))
    checks += [_git(context), Check("version", True, f"se {__version__}")]
    failed = [check.name for check in checks if not check.passed]
    rows = [[check.name, _("pass") if check.passed else _("fail"), check.detail] for check in checks]
    notes = [_("All checks passed")] if not failed else [_("Failed: {checks}").format(checks=_(", ").join(failed))]
    return Result(data={"checks": [check.to_dict() for check in checks], "passed": not failed}, table=Table(headers=[_("Check"), _("Result"), _("Detail")], rows=rows, notes=notes),
                  brief="pass" if not failed else "fail", exit_code=FAILED if failed else 0)

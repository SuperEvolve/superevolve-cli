"""Post-run scoring for one-lookup CLI regressions with verifier command telemetry."""
import argparse
import json
import math
from datetime import datetime

from superevolve_sdk import ApiError

from ..context import Context
from ..errors import invalid_input
from ..i18n import _
from ..output import Result


def score(row: dict, events: list, target: float, workflow: str = "lookup") -> dict:
    outcome = {"task": row["task"], "score": None}
    try:
        elapsed = (datetime.fromisoformat(row["finished_at"]) - datetime.fromisoformat(row["started_at"])).total_seconds()
        if elapsed <= 0 or not isinstance(events, list) or not events:
            return outcome
        if not all(isinstance(e, dict) and type(e.get("exit")) is int and
                   type(e.get("explore")) is bool and type(e.get("query")) is bool for e in events):
            return outcome
        ok = sum(e["exit"] == 0 for e in events)
        explore = sum(e["explore"] for e in events)
        queries = sum(e["query"] and e["exit"] == 0 for e in events)
        repeats = max(0, queries - 1)
        if workflow == "preview-init":
            steps = []
            for event in events:
                args = event.get("args")
                if not isinstance(args, list):
                    return outcome
                if {"-h", "--help", "--version"}.intersection(args):
                    steps.append(None)
                elif args[:3] == ["benchmark", "author", "start"] and "--dry-run" in args:
                    steps.append("both" if any(a == "--sample-dir" or a.startswith("--sample-dir=") for a in args) else "preview")
                elif args[:2] == ["benchmark", "init"]:
                    steps.append("init")
                else:
                    steps.append(None)
            explore = steps.count(None)
            done = [step for step, event in zip(steps, events, strict=True) if step and event["exit"] == 0]
            done = [action for step in done for action in (("preview", "init") if step == "both" else (step,))]
            repeats = len(done) - len(set(done))
            queries = int("preview" in done and "init" in done and done.index("preview") < done.index("init"))
        passed = (not row.get("error_type") and row.get("has_valid_reward", True)
                  and (row.get("rewards") or {}).get("reward") == 1 and queries > 0)
        value = 60 + 20 * min(1, target / elapsed) + 10 * ok / len(events) + 10 / (1 + explore + repeats)
        return dict(outcome, seconds=elapsed, commands=len(events), successful=ok, explorations=explore,
                    repeats=repeats, score=round(value, 3) if passed else 0)
    except (KeyError, ValueError, TypeError):
        return outcome


async def efficiency_command(context: Context, args: argparse.Namespace) -> Result:
    from .files import read_file, trials_of
    if not math.isfinite(args.target_seconds) or args.target_seconds <= 0:
        raise invalid_input(_("Use a positive time target in seconds."))
    rows = []
    async with context.client() as client:
        for trial in await trials_of(client, args.run_id):
            events = []
            if trial.artifacts_readable:
                try:
                    events = json.loads(await read_file(client, args.run_id, trial.trial_id, "verifier/commands.json"))
                except ApiError as exc:
                    if exc.status != 404:
                        raise
                except (ValueError, UnicodeError):
                    pass
            rows.append(score(trial.to_dict(), events, args.target_seconds, args.workflow))
    complete = bool(rows) and all(r["score"] is not None for r in rows)
    totals = {field: sum(r[field] for r in rows) for field in
              ("seconds", "commands", "successful", "explorations", "repeats")} if complete else {}
    if complete:
        totals["success_rate"] = totals["successful"] / totals["commands"]
        totals["score"] = round(sum(r["score"] for r in rows) / len(rows), 2)
    data = {"workflow": args.workflow, "run_id": args.run_id, "target_seconds": args.target_seconds, "complete": complete, "totals": totals, "trials": rows}
    lines = [json.dumps(totals)] if complete else [_("Incomplete command telemetry. No aggregate score.")]
    return Result(data=data, lines=lines)

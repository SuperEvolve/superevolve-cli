"""Account for distinct tasks independently from scores, retries and pass counts."""
import argparse
import json

from ..context import Context
from ..errors import invalid_input
from ..i18n import _
from ..output import Result
from .files import trials_of


def coverage(items, selected, graded, plan):
    pool = {item["task_id"] for item in items}
    groups = {}
    for key, ids in plan.items():
        tasks = set(ids)
        groups[key] = {"expected": len(tasks), "available": len(tasks & pool), "selected": len(tasks & selected),
                       "graded": len(tasks & graded), "missing": sorted(tasks - graded)}
    return {"available": len(pool), "selected": len(selected), "graded": len(graded),
            "ungraded": sorted(selected - graded), "not_selected": sorted(pool - selected),
            "unmapped": sorted(pool.difference(*plan.values())), "dimensions": groups}


async def coverage_command(context: Context, args: argparse.Namespace) -> Result:
    async with context.client() as client:
        run = await client.get("/v1/eval-runs/{run_id}", path={"run_id": args.run_id})
        if run.get("holdout") or not isinstance(run.get("task_ids"), list):
            raise invalid_input(_("Task coverage is unavailable for hidden selections."))
        index = await client.get("/v1/benchmarks/{name}/tasks", path={"name": run["benchmark"]},
                                 query={"include_metadata": "true", "version": str(run["version"]), "split": run["split"]})
        trials = await trials_of(client, args.run_id)
    items = index["items"]
    plan = {}
    if args.plan:
        try:
            plan = json.loads(context.path(args.plan).read_text())
        except (ValueError, OSError) as error:
            raise invalid_input(str(error)) from error
        if not isinstance(plan, dict) or not plan or not all(
            k.strip() and isinstance(v, list) and all(isinstance(i, str) and i.strip() for i in v) for k, v in plan.items()
        ):
            raise invalid_input(_("Use a JSON object mapping capability names to task ID arrays."))
    else:
        for item in items:
            meta = item.get("metadata") or {}
            labels = meta.get("capabilities")
            if not isinstance(labels, list):
                labels = [meta.get("dimension_id", meta.get("category"))]
            for label in labels:
                if isinstance(label, str) and label.strip():
                    plan.setdefault(label.strip(), []).append(item["task_id"])
    selected = set(run["task_ids"])
    graded = set()
    for trial in trials:
        row = trial.to_dict()
        if row.get("has_valid_reward") is True and not row.get("error_type") and row.get("state") == "finished":
            graded.add(trial.task)
    data = coverage(items, selected, graded & selected, plan)
    data["source"] = "plan" if args.plan else "metadata"
    data["gaps"] = [key for key, info in data["dimensions"].items() if not info["expected"] or info["missing"]]
    lines = [_("Graded {graded} distinct tasks, selected {selected}, available {available}.").format(**data)]
    if not args.plan:
        lines.append(_("Categories alone cannot establish business coverage. Use --plan to check missing capabilities."))
    for key, group in data["dimensions"].items():
        lines.append(f"{key}  {group['graded']}/{group['expected']}" if group["expected"] else f"{key}  " + _("No tasks defined"))
    return Result(data=data, lines=lines)

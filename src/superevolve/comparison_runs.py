"""Optional provenance for the two columns of an immutable local comparison."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .errors import CliError, invalid_input
from .i18n import _


def provenance(value: dict, count: int) -> dict:
    result = {}
    if "case_ids" in value:
        keys = value["case_ids"]
        if not (isinstance(keys, list) and len(keys) == count and all(isinstance(k, str) and k.strip() for k in keys)
                and len(set(keys)) == count):
            raise invalid_input(_("Provide one unique case ID per row"))
        result["case_ids"] = keys
    if "runs" in value:
        runs = value["runs"]
        if not (isinstance(runs, list) and len(runs) == 2 and all(_valid(run) for run in runs)
                and runs[0]["id"] != runs[1]["id"]):
            raise invalid_input(_("Provide two distinct run IDs and optional positive rule numbers"))
        result["runs"] = runs
    return result


def _valid(run: object) -> bool:
    if not isinstance(run, dict) or not isinstance(run.get("id"), str) or not run["id"].strip():
        return False
    if run.keys() - {"id", "rule", "review"}:
        return False
    if "rule" not in run:
        return "review" not in run
    return (type(run["rule"]) is int and 0 < run["rule"] <= 2**53 - 1
            and ("review" not in run or run["review"] in ("accepted", "pending")))


def indexed(root: Path, key: str, data: dict) -> dict:
    """Historical links live beside the original page, never change its hash or timestamp."""
    path = root / "records" / (key + ".json")
    if "runs" not in data and not path.is_symlink() and path.is_file():
        try:
            info = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(info, dict):
                return provenance(info, len(data["rows"]))
        except (OSError, ValueError, CliError):
            pass
    return provenance(data, len(data["rows"]))


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def summary(data: dict, info: dict) -> dict:
    # Matching never relies on position or on the display name alone.
    keys = info.get("case_ids")
    inputs = [_digest([r["original"], r.get("group"), ["id", keys[i]] if keys else ["context", r.get("context")]])
              for i, r in enumerate(data["rows"])]
    result = {"inputs": _digest(sorted(inputs)) if len(set(inputs)) == len(inputs) else None}
    if "runs" in info:
        result["runs"] = [
            {**run, "result": _digest(sorted((k, _digest([r[side], r.get(side + "_meta")]))
                                            for k, r in zip(inputs, data["rows"], strict=True)))}
            for run, side in zip(info["runs"], ("before", "after"), strict=True)
        ]
    return result


def check_reuse(data: dict, history: list[dict]) -> None:
    if clashes(data, history):
        raise invalid_input(_("A run ID already refers to different inputs, outputs or rules. A new run needs an ID of its own; to correct or extend a table of the same run, add --redraft."))


def clashes(data: dict, history: list[dict]) -> list[dict]:
    """The saved tables in which a run of this one has other inputs, outputs or rules."""
    found = []
    runs = {run["id"]: run for run in summary(data, data)["runs"]}
    for view in history:
        if data.get("task_id") or view.get("task_id"):
            if (data.get("task_id"), data.get("scope")) != (view.get("task_id"), view.get("scope")):
                continue
        elif view["title"] != data["title"]:
            continue
        for previous in view.get("runs", []):
            current = runs.get(previous["id"])
            if current and (current["result"] != previous["result"] or current.get("rule") != previous.get("rule")):
                found.append(view)
                break
    return found

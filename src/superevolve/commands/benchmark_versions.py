"""Cloud benchmark version selectors and check results."""

from __future__ import annotations

from typing import Any

from ..errors import invalid_input
from ..i18n import _
from ..output import Table


def parse_benchmark_ref(ref: str) -> tuple[str, str | None]:
    if "@" in ref:
        name, ver = ref.split("@", 1)
        if not name or not ver:
            raise invalid_input(_("benchmark reference {ref!r} is malformed: write <name> or <name>@<version>").format(ref=ref))
        return name, ver
    return ref, None


def gate_labels() -> dict[str, str]:
    """What a person reads for the 4 quality gates (never the raw gate names), in the order they run."""
    return {"static": _("Format"), "sandbox": _("Runs in sandbox"), "rollout": _("Model trials"), "agent": _("AI review")}


def status_labels() -> dict[str, str]:
    return {"passed": _("passed"), "failed": _("failed"), "running": _("checking"), "pending": _("pending"), "error": _("error"), "waived": _("waived")}


def badge_for(version: dict[str, Any]) -> str:
    if version.get("verified"):
        return _("every task passed")
    states = {gate.get("state") for gate in (version.get("gates") or {}).values()}
    if states.intersection({"failed", "error"}):
        return _("needs work")
    if "running" in states:
        return _("checking")
    if "waived" in states:
        return _("has waivers")
    return _("not checked yet")


def check_matrix(matrix: dict[str, Any]) -> tuple[list[str], Table]:
    """A version's checks: its badge, each gate's tally and the trial means, then a row per task."""
    tag = matrix.get("version_tag") or f"v{matrix.get('version')}"
    lines = [_("Benchmark {name}@{tag}  [{badge}]").format(name=matrix["benchmark"], tag=tag, badge=badge_for(matrix))]
    labels, statuses = gate_labels(), status_labels()
    gates = matrix.get("gates") or {}
    gate_parts = []
    for key, label in labels.items():
        g = gates.get(key) or {}
        gate_parts.append(f"{label} {g.get('passed', 0)}/{g.get('total', 0)} ({statuses.get(g.get('state', 'pending'), g.get('state', ''))})")
    lines.append(_("Checks: {gates}").format(gates=_(" | ").join(gate_parts)))
    means = matrix.get("rollout_means") or {}
    if means.get("strong") is not None and means.get("weak") is not None:
        strong, weak = (f"{means[key] * 100:.1f}" for key in ("strong", "weak"))
        if means.get("target") is not None:
            lines.append(_("Trial mean scores: target {target} · strong model {strong} · weak model {weak}").format(
                target=f"{means['target'] * 100:.1f}", strong=strong, weak=weak))
        else:
            lines.append(_("Trial mean scores: strong model {strong} · weak model {weak}").format(strong=strong, weak=weak))
    rows = []
    for task in matrix.get("tasks") or []:
        checks = task.get("checks") or {}
        cells = []
        for key in labels:
            check = checks.get(key) or {}
            status = statuses.get(check.get("status", "pending"), "?")
            cells.append(_("{status} (reused)").format(status=status) if check.get("reused_from") else status)
        rows.append([task["task_id"], task["split"], *cells])
    table = Table(headers=[_("Task"), _("Split"), *labels.values()], rows=rows)
    return lines, table

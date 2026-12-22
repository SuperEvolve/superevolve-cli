"""How values read for a person: sizes, scores, times, a run's progress line."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from superevolve_sdk import models

from .i18n import _, ngettext


def held_out_note() -> str:
    return _("held out: scores only, no per-task artifacts")


def size(count: int) -> str:
    value = float(count)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{int(value)} B" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    raise AssertionError("unreachable")


def score(value: float | None) -> str:
    return "-" if value is None else f"{value:.3f}"


def credits(value: float | None) -> str:
    if value is None:
        return _("not recorded")
    return _("{amount} credits").format(amount=f"{value:.6f}".rstrip("0").rstrip("."))


def model_charge(total: float | None, agent: float | None, verifier: float | None) -> str:
    if total is None:
        return _("no model charges recorded yet")
    parts = (_("no breakdown recorded") if agent is None and verifier is None
             else _("agent {agent}, grading {verifier}").format(agent=credits(agent), verifier=credits(verifier)))
    return _("models charged {total} ({parts})").format(total=credits(total), parts=parts)


def judge_lines(model: object) -> list[str]:
    """A frozen grading configuration, even when no model call was needed."""
    return [_("  Selected judge model: {model}").format(model=model)] if isinstance(model, str) else []


def delta(value: float | None) -> str:
    return "-" if value is None else f"{value:+.3f}"


def when(value: Any) -> str:
    """A time the service gave (an ISO 8601 string, or a datetime as a model parses it), to the second."""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, str):
        return value.replace("T", " ")[:19]
    return "-"


def splits(counts: dict[str, int]) -> str:
    return _(", ").join(ngettext("{name} {count} task", "{name} {count} tasks", count).format(name=name, count=count) for name, count in counts.items())


def state(value: str) -> str:
    """A run's or a trial's state, shown in the reader's language. --json keeps the service's value;
    a state this se does not know yet is shown as the service gave it."""
    labels = {"queued": _("queued"), "running": _("running"), "paused": _("paused"), "cancelling": _("cancelling"),
              "finished": _("finished"), "cancelled": _("cancelled"), "failed": _("failed")}
    return labels.get(value, value)


def rewards(run: models.EvalRun) -> str:
    """Each reward's mean over the trials that have it, as the run reports them. The graders' usual
    single reward, named `reward`, reads as the mean score."""
    parts = []
    for name, reward in run.rewards.additional_properties.items():
        mean = reward.mean if isinstance(reward.mean, float | int) else None
        count = reward.count if isinstance(reward.count, int) else 0
        if name == "reward":
            parts.append(ngettext("mean score {mean} ({count} task)", "mean score {mean} ({count} tasks)", count).format(mean=score(mean), count=count))
        else:
            parts.append(ngettext("{name} mean {mean} ({count} task)", "{name} mean {mean} ({count} tasks)", count).format(name=name, mean=score(mean), count=count))
    return "  ".join(parts) or "-"


def progress(run: models.EvalRun, elapsed: float) -> str:
    """One line of a run being waited for, as the guides show it."""
    trials = run.trials
    line = _("[{elapsed}s] {state}  finished {finished}/{total}  running {running}  queued {queued}  {rewards}").format(
        elapsed=f"{elapsed:5.0f}", state=state(run.state), finished=trials.finished, total=trials.total, running=trials.running, queued=trials.queued, rewards=rewards(run))
    environments = run.environments
    if isinstance(environments, models.EvalRunEnvironmentsType0) and environments.ready < environments.total:
        line += _("  task images {ready}/{total} ready").format(ready=environments.ready, total=environments.total)
    if isinstance(run.error_code, str):
        line += f"  {run.error_code}"
    return line


def held_out(run: models.EvalRun) -> str:
    return _("run {run} used the held-out split {split}, which gives the total score only: {rewards}").format(run=run.eval_run_id, split=run.split, rewards=rewards(run))

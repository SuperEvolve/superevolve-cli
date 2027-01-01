"""One criterion of some questions changed by the person. The others keep their text and the scores given on them:
SuperEval judges again only what changed, and only the answers it had scored."""
from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import httpx

from .comparison_rubrics import ROUTE
from .comparison_scores import answers
from .comparison_sync import headers
from .errors import CliError, invalid_input
from .i18n import _


def rows_of(given: str, count: int) -> list[int]:
    """"2", "1,3-5" or "all", as row numbers from 1."""
    if given == "all":
        return list(range(1, count + 1))
    rows: set[int] = set()
    for part in given.split(","):
        first, _dash, last = part.strip().partition("-")
        if not first.isdecimal() or _dash and not last.isdecimal():
            raise invalid_input(_("Rows are numbers such as 2 or 1,3-5, or all"))
        rows.update(range(int(first), int(last or first) + 1) if int(last or first) <= count else (0,))
    if not rows or min(rows) < 1:
        raise invalid_input(_("Rows of this table are 1 to {count}").format(count=count))
    return sorted(rows)


def found(held: list[str], said: str) -> str | None:
    """The criterion meant: by its number in the row, by its text, or by words only one of them has."""
    if said.isdecimal():
        return held[int(said) - 1] if 1 <= int(said) <= len(held) else None
    if said in held:
        return said
    having = [one for one in held if said in one]
    return having[0] if len(having) == 1 else None


def change(place: Mapping[str, str], task: str, question: str, client: httpx.Client, *, was: str | None, text: str | None) -> list[str]:
    """The texts of the question's criteria after the change."""
    body = {"task_id": task, **({"was": was} if was is not None else {}), **({"text": text} if text is not None else {})}
    try:
        answer = client.patch(f"{place['eval']}{ROUTE}/{question}", headers=headers(place), json=body)
        given = answer.json()
        if answer.status_code == 200:
            return [one["text"] for one in given["criteria"]]
        raise CliError(given["error"].get("code") or "criteria_failed", given["error"]["message"], 2)
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        raise CliError("unavailable", _("SuperEval could not be reached. Run this again: a change made already is not made twice."), 2) from error


def every_answer(root: Path, task: str, source: str) -> tuple[dict[str, dict], dict[str, dict]]:
    """What SuperEval judges of the whole table: the standard answers, then those of every column."""
    from .comparison import versions
    from .comparison_tasks import task_views
    actual: dict[str, dict] = {}
    for view in task_views(versions(root), task):  # What was scored before is not paid for again.
        if view["scope"] != "audit":
            actual |= answers(root, task, view["id"], "after") or {}
    return answers(root, task, source, "before") or {}, actual

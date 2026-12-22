"""Read-only identity check. Equal task IDs do not guarantee equal content."""
import json
from pathlib import Path

from superevolve_sdk import Client

from ..errors import invalid_input
from ..i18n import _
from ..output import Result


async def preview(client: Client, directory: Path, name: str, auto_split: str | None) -> Result:
    ids = {p.name for p in directory.iterdir() if (p / "task.toml").is_file()}
    if not ids:
        raise invalid_input(_("No tasks with task.toml found."))
    manifest = directory / "splits.json"
    expected = {task: "train" for task in ids} if auto_split == "train=1" else {}
    if manifest.exists():
        try:
            splits = json.loads(manifest.read_text())["splits"]
            expected = {task: split for split, tasks in splits.items() for task in tasks}
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise invalid_input(_("Invalid splits.json")) from exc
    catalog = await client.get("/v1/benchmarks")
    matches = []
    for row in catalog["benchmarks"]:
        if row["owner"] == "builtin":
            continue
        other = row["name"]
        payload = await client.get("/v1/benchmarks/{name}/tasks", path={"name": other})
        remote = set(payload["tasks"])
        overlap = ids & remote
        if not overlap and name != other:
            continue
        assigned = {item["task_id"]: item["split"] for item in payload.get("items") or []}
        conflicts = sorted(t for t in overlap if t in expected and t in assigned and expected[t] != assigned[t])
        known = bool(overlap) and overlap <= expected.keys() and overlap <= assigned.keys()
        matches.append({"name": other, "shared": len(overlap), "same_ids": ids == remote,
                            "split_conflicts": conflicts, "compatible": known and not conflicts})
    candidates = [m["name"] for m in matches if m["same_ids"] and m["compatible"]]
    existing = next((m for m in matches if m["name"] == name), None)
    if existing:
        action = "version" if existing["same_ids"] and existing["compatible"] else "review"
    elif len(candidates) == 1:
        action = "reuse_candidate"
    else:
        action = "review" if matches else "create"
    suggested = name if action in ("version", "create") else candidates[0] if action == "reuse_candidate" else None
    lines = [_("Preview only. No uploads. Compare task content before reusing a name.")]
    for m in matches:
        lines.append(_("{name}: {shared} shared IDs, {conflicts} split conflicts").format(
            name=m["name"], shared=m["shared"], conflicts=len(m["split_conflicts"])))
    lines.append(f"{action}  {suggested or '-'}")
    return Result(data={"action": action, "name": name, "suggested_name": suggested, "matches": matches, "dry_run": True}, lines=lines)

"""The icons this computer's plugins and skills declare, as `se agent connect` sends them for the web
console to show beside each one.

- A plugin's is `composerIcon`, or else `logo`, of its manifest: `interface` of `.codex-plugin/plugin.json`
  (developers.openai.com/codex/plugins), or the top level of `.cursor-plugin/plugin.json`,
  `.claude-plugin/plugin.json` or `plugin.json`.
- A skill's is `icon_small`, or else `icon_large`, of `interface` in its `agents/openai.yaml`
  (developers.openai.com/codex/skills). A plugin's skills go by the plugin's icon.

Only an SVG or PNG inside the plugin's or skill's own directory, at most ICON_LIMIT bytes, is read; a
link that leads outside is not followed. When several agents hold the same plugin, the first icon found is it.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from .local_agents import (
    NAME_LIMIT,
    _folders,
    _json,
    inside,
    installed,
    plugin_dirs,
    read_skill,
    user_dirs,
)

ICON_LIMIT = 64 * 1024
# The most icons sent, and their total size, as the service takes them.
ICONS_LIMIT = 200
TOTAL_LIMIT = 4 * 1024 * 1024
MANIFESTS = (".codex-plugin/plugin.json", ".cursor-plugin/plugin.json", ".claude-plugin/plugin.json", "plugin.json")
BRAND_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")
PNG = b"\x89PNG\r\n\x1a\n"


def read_icon(root: Path, named: Any) -> dict[str, str] | None:
    """The image a manifest names, when it is one that may be sent."""
    if not isinstance(named, str) or not named or "://" in named:
        return None
    path = root / named
    try:
        if not inside(root, path) or not path.is_file() or path.stat().st_size > ICON_LIMIT:
            return None
        data = path.read_bytes()
    except (OSError, ValueError):
        return None
    if data.startswith(PNG):
        media_type = "image/png"
    elif path.suffix.lower() == ".svg" and b"<svg" in data:
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            return None
        media_type = "image/svg+xml"
    else:
        return None
    if len(data) > ICON_LIMIT:
        return None
    return {"media_type": media_type, "data": base64.b64encode(data).decode("ascii")}


def plugin_icon(root: Path) -> dict[str, str] | None:
    for name in MANIFESTS:
        manifest = _json(root / name)
        if not isinstance(manifest, dict):
            continue
        interface = manifest.get("interface")
        places = [interface, manifest] if isinstance(interface, dict) else [manifest]
        for key in ("composerIcon", "logo"):
            for place in places:
                icon = read_icon(root, place.get(key))
                if icon is None:
                    continue
                color = next((place["brandColor"] for place in places if isinstance(place.get("brandColor"), str)), None)
                return {**icon, "brand_color": color} if color and BRAND_COLOR.fullmatch(color) else icon
    return None


def skill_icon(folder: Path) -> dict[str, str] | None:
    """Of `agents/openai.yaml` only the two one-line strings are needed, not the rest of YAML."""
    path = folder / "agents/openai.yaml"
    try:
        if not inside(folder, path) or path.stat().st_size > ICON_LIMIT:
            return None
        text = path.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return None
    for key in ("icon_small", "icon_large"):
        match = re.search(rf"^[ \t]+{key}:[ \t]*(?:\"([^\"\n]+)\"|'([^'\n]+)'|([^\s#\"'][^\n#]*))", text, re.MULTILINE)
        icon = read_icon(folder, (match[1] or match[2] or match[3]).strip()) if match else None
        if icon:
            return icon
    return None


def icons_of(home: Path, environ: Mapping[str, str], project: Path | None = None, **found: Any) -> list[dict[str, str]]:
    """Every icon to send: whose it is (`type` plugin or skill, `name` as the report names it) and the image."""
    icons: dict[tuple[str, str], dict[str, str]] = {}
    total = 0

    def add(kind: str, name: str, icon: dict[str, str] | None) -> None:
        nonlocal total
        if icon is None or (kind, name) in icons or len(icons) >= ICONS_LIMIT or total + len(icon["data"]) > TOTAL_LIMIT:
            return
        total += len(icon["data"])
        icons[(kind, name)] = {"type": kind, "name": name, **icon}

    agents = installed(home, environ, **found)
    for agent in agents:
        for root, _scope, plugin in _plugin_roots(plugin_dirs(agent, home, environ, project)):
            if ("plugin", plugin) not in icons:
                add("plugin", plugin[:NAME_LIMIT], plugin_icon(root))
    for agent in agents:
        directories = [project / name for name in agent.project_dirs] if project is not None else []
        for directory in [*directories, *user_dirs(agent, home, environ)]:
            for folder in _folders(directory):
                if not (folder / "agents/openai.yaml").is_file():
                    continue
                skill = read_skill(folder)
                if skill is not None and ("skill", skill["name"]) not in icons:
                    add("skill", skill["name"], skill_icon(folder))
    return list(icons.values())


def _plugin_roots(directories: Iterable[tuple[Path, str, str]]) -> Iterable[tuple[Path, str, str]]:
    """The plugin's own directory for each of its skills directories: the nearest one holding a manifest."""
    seen: set[tuple[Path, str]] = set()
    for directory, scope, plugin in directories:
        for root in list(directory.parents)[:3]:
            if any((root / name).is_file() for name in MANIFESTS):
                if (root, plugin) not in seen:
                    seen.add((root, plugin))
                    yield root, scope, plugin
                break


def icons_digest(icons: list[dict[str, str]]) -> str:
    return hashlib.sha256(json.dumps(icons, sort_keys=True).encode()).hexdigest()

"""How the head of a column writes a model and an agent, wherever they ran. The console has the same (super-evolve/web/src/lib/scaffold.ts)."""
from __future__ import annotations

import re

BRANDS = {"deepseek": "DeepSeek", "gpt": "GPT", "glm": "GLM", "minimax": "MiniMax"}
DRIVERS = {"dsh": "DSH", "claude": "Claude Code", "codex": "Codex", "cursor": "Cursor", "opencode": "OpenCode"}


def model_name(model: str) -> str:
    """A model's id as it is written: deepseek-v4-1-flash is DeepSeek V4.1 Flash."""
    model = re.sub(r"\[[^\]]*\]$", "", model)  # claude-opus-5-6[1m]
    plain = re.sub(r"(?<=\d)-(?=\d{1,2}(?:-|$))", ".", model.rsplit("/", 1)[-1])
    said = " ".join(BRANDS.get(part.lower()) or (part.upper() if re.fullmatch(r"[vV]\d.*|\d+(?:\.\d+)?[bBkK]", part) else part[:1].upper() + part[1:]) for part in plain.split("-") if part)
    return re.sub(r"^GPT (?=\d)", "GPT-", said)


def driver_name(agent: str) -> str:
    return DRIVERS.get(agent.lower().removesuffix("-code"), agent)

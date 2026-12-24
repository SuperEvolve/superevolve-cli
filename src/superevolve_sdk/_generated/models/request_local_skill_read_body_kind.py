from enum import StrEnum


class RequestLocalSkillReadBodyKind(StrEnum):
    ANTIGRAVITY = "antigravity"
    CLAUDE_CODE = "claude-code"
    CODEX = "codex"
    CURSOR = "cursor"
    DSH = "dsh"
    TRAE = "trae"
    WORKBUDDY = "workbuddy"

    def __str__(self) -> str:
        return str(self.value)

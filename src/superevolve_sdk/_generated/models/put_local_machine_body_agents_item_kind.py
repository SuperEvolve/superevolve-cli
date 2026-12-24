from enum import StrEnum


class PutLocalMachineBodyAgentsItemKind(StrEnum):
    ANTIGRAVITY = "antigravity"
    CLAUDE_CODE = "claude-code"
    CODEX = "codex"
    CURSOR = "cursor"
    DSH = "dsh"
    TRAE = "trae"
    WORKBUDDY = "workbuddy"

    def __str__(self) -> str:
        return str(self.value)

from enum import StrEnum


class ChangeSessionPromptPreviewBodyAction(StrEnum):
    DEFAULT = "default"
    DEPLOY = "deploy"
    PIN = "pin"
    ROLLBACK = "rollback"

    def __str__(self) -> str:
        return str(self.value)

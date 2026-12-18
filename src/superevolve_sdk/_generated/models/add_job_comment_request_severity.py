from enum import StrEnum


class AddJobCommentRequestSeverity(StrEnum):
    BLOCKER = "blocker"
    INFO = "info"
    SUGGESTION = "suggestion"

    def __str__(self) -> str:
        return str(self.value)

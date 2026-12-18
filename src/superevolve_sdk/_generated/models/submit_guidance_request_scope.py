from enum import StrEnum


class SubmitGuidanceRequestScope(StrEnum):
    ONCE = "once"
    PERSISTENT = "persistent"

    def __str__(self) -> str:
        return str(self.value)

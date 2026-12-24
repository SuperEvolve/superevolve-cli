from enum import StrEnum


class DecideConnectorApprovalBodyDecision(StrEnum):
    CONNECTOR = "connector"
    ONCE = "once"
    REJECT = "reject"
    TOOL = "tool"

    def __str__(self) -> str:
        return str(self.value)

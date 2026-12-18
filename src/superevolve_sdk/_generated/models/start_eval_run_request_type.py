from enum import StrEnum


class StartEvalRunRequestType(StrEnum):
    AGENT = "agent"
    NOP = "nop"
    ORACLE = "oracle"

    def __str__(self) -> str:
        return str(self.value)

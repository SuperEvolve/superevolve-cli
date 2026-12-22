from enum import StrEnum


class PutLocalMachineBodyAgentsItemSkillsItemScope(StrEnum):
    PROJECT = "project"
    USER = "user"

    def __str__(self) -> str:
        return str(self.value)

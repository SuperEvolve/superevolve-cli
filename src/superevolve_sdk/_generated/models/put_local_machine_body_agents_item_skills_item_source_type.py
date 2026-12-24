from enum import StrEnum


class PutLocalMachineBodyAgentsItemSkillsItemSourceType(StrEnum):
    PLUGIN = "plugin"
    REPOSITORY = "repository"

    def __str__(self) -> str:
        return str(self.value)

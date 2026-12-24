from enum import StrEnum


class PutLocalMachineIconsBodyIconsItemType(StrEnum):
    PLUGIN = "plugin"
    SKILL = "skill"

    def __str__(self) -> str:
        return str(self.value)

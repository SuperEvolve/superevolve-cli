from enum import StrEnum


class AnswerLocalSkillReadBodyType0State(StrEnum):
    READY = "ready"

    def __str__(self) -> str:
        return str(self.value)

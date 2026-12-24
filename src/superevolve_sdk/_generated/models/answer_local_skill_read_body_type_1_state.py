from enum import StrEnum


class AnswerLocalSkillReadBodyType1State(StrEnum):
    UNAVAILABLE = "unavailable"

    def __str__(self) -> str:
        return str(self.value)

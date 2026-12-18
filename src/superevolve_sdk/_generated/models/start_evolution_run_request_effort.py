from enum import StrEnum


class StartEvolutionRunRequestEffort(StrEnum):
    BALANCED = "balanced"
    DEEP = "deep"
    FAST = "fast"

    def __str__(self) -> str:
        return str(self.value)

from enum import StrEnum


class StartEvolutionRunRequestConfigMethod(StrEnum):
    META_HARNESS = "meta_harness"

    def __str__(self) -> str:
        return str(self.value)

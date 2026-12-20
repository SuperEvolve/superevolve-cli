from enum import StrEnum


class CreatePlazaSubmissionRequestEvidenceKind(StrEnum):
    ARTIFACTS = "artifacts"
    BENCHMARK = "benchmark"
    BOTH = "both"

    def __str__(self) -> str:
        return str(self.value)

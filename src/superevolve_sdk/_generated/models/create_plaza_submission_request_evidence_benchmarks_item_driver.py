from enum import StrEnum


class CreatePlazaSubmissionRequestEvidenceBenchmarksItemDriver(StrEnum):
    CLAUDE = "claude"
    CODEX = "codex"
    CUSTOM = "custom"
    DSH = "dsh"
    OPENCODE = "opencode"

    def __str__(self) -> str:
        return str(self.value)

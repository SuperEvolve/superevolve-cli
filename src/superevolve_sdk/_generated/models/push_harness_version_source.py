from enum import StrEnum


class PushHarnessVersionSource(StrEnum):
    GIT_IMPORT = "git_import"
    MANUAL = "manual"

    def __str__(self) -> str:
        return str(self.value)

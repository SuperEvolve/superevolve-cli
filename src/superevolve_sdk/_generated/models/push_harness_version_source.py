from enum import StrEnum


class PushHarnessVersionSource(StrEnum):
    GIT_IMPORT = "git_import"

    def __str__(self) -> str:
        return str(self.value)

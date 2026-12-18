from enum import StrEnum


class DownloadSessionFileRoot(StrEnum):
    CONVERSATION = "conversation"
    MEMBER = "member"

    def __str__(self) -> str:
        return str(self.value)

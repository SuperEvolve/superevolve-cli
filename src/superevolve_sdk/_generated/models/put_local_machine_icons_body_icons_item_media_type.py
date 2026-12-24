from enum import StrEnum


class PutLocalMachineIconsBodyIconsItemMediaType(StrEnum):
    IMAGEPNG = "image/png"
    IMAGESVGXML = "image/svg+xml"

    def __str__(self) -> str:
        return str(self.value)

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define

if TYPE_CHECKING:
    from ..models.put_local_machine_icons_body_icons_item import (
        PutLocalMachineIconsBodyIconsItem,
    )


T = TypeVar("T", bound="PutLocalMachineIconsBody")


@_attrs_define
class PutLocalMachineIconsBody:
    """
    Attributes:
        icons (list[PutLocalMachineIconsBodyIconsItem]): One for each plugin or skill at most.
    """

    icons: list[PutLocalMachineIconsBodyIconsItem]

    def to_dict(self) -> dict[str, Any]:
        icons = []
        for icons_item_data in self.icons:
            icons_item = icons_item_data.to_dict()
            icons.append(icons_item)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "icons": icons,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.put_local_machine_icons_body_icons_item import (
            PutLocalMachineIconsBodyIconsItem,
        )

        d = dict(src_dict)
        icons = []
        _icons = d.pop("icons")
        for icons_item_data in _icons:
            icons_item = PutLocalMachineIconsBodyIconsItem.from_dict(icons_item_data)

            icons.append(icons_item)

        put_local_machine_icons_body = cls(
            icons=icons,
        )

        return put_local_machine_icons_body

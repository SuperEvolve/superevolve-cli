from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.put_local_machine_icons_body_icons_item_media_type import (
    PutLocalMachineIconsBodyIconsItemMediaType,
)
from ..models.put_local_machine_icons_body_icons_item_type import (
    PutLocalMachineIconsBodyIconsItemType,
)
from ..types import UNSET, Unset

T = TypeVar("T", bound="PutLocalMachineIconsBodyIconsItem")


@_attrs_define
class PutLocalMachineIconsBodyIconsItem:
    """
    Attributes:
        type_ (PutLocalMachineIconsBodyIconsItemType):
        name (str):
        media_type (PutLocalMachineIconsBodyIconsItemMediaType):
        data (str): The image in base64, at most 64 KiB decoded.
        brand_color (str | Unset):
    """

    type_: PutLocalMachineIconsBodyIconsItemType
    name: str
    media_type: PutLocalMachineIconsBodyIconsItemMediaType
    data: str
    brand_color: str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        type_ = self.type_.value

        name = self.name

        media_type = self.media_type.value

        data = self.data

        brand_color = self.brand_color

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "type": type_,
                "name": name,
                "media_type": media_type,
                "data": data,
            }
        )
        if brand_color is not UNSET:
            field_dict["brand_color"] = brand_color

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        type_ = PutLocalMachineIconsBodyIconsItemType(d.pop("type"))

        name = d.pop("name")

        media_type = PutLocalMachineIconsBodyIconsItemMediaType(d.pop("media_type"))

        data = d.pop("data")

        brand_color = d.pop("brand_color", UNSET)

        put_local_machine_icons_body_icons_item = cls(
            type_=type_,
            name=name,
            media_type=media_type,
            data=data,
            brand_color=brand_color,
        )

        return put_local_machine_icons_body_icons_item

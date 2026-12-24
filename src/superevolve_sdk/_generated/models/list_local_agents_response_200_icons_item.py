from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="ListLocalAgentsResponse200IconsItem")


@_attrs_define
class ListLocalAgentsResponse200IconsItem:
    """
    Attributes:
        machine_id (str):
        type_ (str):
        name (str): The plugin's name, or the skill's as `skills` lists it.
        sha256 (str):
        brand_color (str | Unset): The plugin's own color (`#RRGGBB`), for an icon that has none.
    """

    machine_id: str
    type_: str
    name: str
    sha256: str
    brand_color: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        machine_id = self.machine_id

        type_ = self.type_

        name = self.name

        sha256 = self.sha256

        brand_color = self.brand_color

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "machine_id": machine_id,
                "type": type_,
                "name": name,
                "sha256": sha256,
            }
        )
        if brand_color is not UNSET:
            field_dict["brand_color"] = brand_color

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        machine_id = d.pop("machine_id")

        type_ = d.pop("type")

        name = d.pop("name")

        sha256 = d.pop("sha256")

        brand_color = d.pop("brand_color", UNSET)

        list_local_agents_response_200_icons_item = cls(
            machine_id=machine_id,
            type_=type_,
            name=name,
            sha256=sha256,
            brand_color=brand_color,
        )

        list_local_agents_response_200_icons_item.additional_properties = d
        return list_local_agents_response_200_icons_item

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties

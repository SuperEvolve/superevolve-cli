from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="WorkspaceToolOptionsResponse200ToolsItem")


@_attrs_define
class WorkspaceToolOptionsResponse200ToolsItem:
    """
    Attributes:
        name (str):
        title (str):
        description (str):
        platform (str):
        category (str):
        max_charge_micro_credits (int):
        price_micro_credits (int):
        granted_maximum (int | None):
    """

    name: str
    title: str
    description: str
    platform: str
    category: str
    max_charge_micro_credits: int
    price_micro_credits: int
    granted_maximum: int | None
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        title = self.title

        description = self.description

        platform = self.platform

        category = self.category

        max_charge_micro_credits = self.max_charge_micro_credits

        price_micro_credits = self.price_micro_credits

        granted_maximum: int | None
        granted_maximum = self.granted_maximum

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "title": title,
                "description": description,
                "platform": platform,
                "category": category,
                "max_charge_micro_credits": max_charge_micro_credits,
                "price_micro_credits": price_micro_credits,
                "granted_maximum": granted_maximum,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name")

        title = d.pop("title")

        description = d.pop("description")

        platform = d.pop("platform")

        category = d.pop("category")

        max_charge_micro_credits = d.pop("max_charge_micro_credits")

        price_micro_credits = d.pop("price_micro_credits")

        def _parse_granted_maximum(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        granted_maximum = _parse_granted_maximum(d.pop("granted_maximum"))

        workspace_tool_options_response_200_tools_item = cls(
            name=name,
            title=title,
            description=description,
            platform=platform,
            category=category,
            max_charge_micro_credits=max_charge_micro_credits,
            price_micro_credits=price_micro_credits,
            granted_maximum=granted_maximum,
        )

        workspace_tool_options_response_200_tools_item.additional_properties = d
        return workspace_tool_options_response_200_tools_item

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

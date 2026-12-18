from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="ToolSummary")


@_attrs_define
class ToolSummary:
    """
    Attributes:
        name (str):
        title (str):
        description (str):
        platform (str):
        category (str):
        max_charge_micro_credits (int):
        price_micro_credits (int):
    """

    name: str
    title: str
    description: str
    platform: str
    category: str
    max_charge_micro_credits: int
    price_micro_credits: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        title = self.title

        description = self.description

        platform = self.platform

        category = self.category

        max_charge_micro_credits = self.max_charge_micro_credits

        price_micro_credits = self.price_micro_credits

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

        tool_summary = cls(
            name=name,
            title=title,
            description=description,
            platform=platform,
            category=category,
            max_charge_micro_credits=max_charge_micro_credits,
            price_micro_credits=price_micro_credits,
        )

        tool_summary.additional_properties = d
        return tool_summary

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

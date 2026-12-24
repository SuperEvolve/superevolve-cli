from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.connector_allowed_tools_item import ConnectorAllowedToolsItem


T = TypeVar("T", bound="ConnectorAllowed")


@_attrs_define
class ConnectorAllowed:
    """What the member allowed their agent from then on, beside reading

    Attributes:
        all_ (bool): Every tool of the connector
        tools (list[ConnectorAllowedToolsItem]):
    """

    all_: bool
    tools: list[ConnectorAllowedToolsItem]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        all_ = self.all_

        tools = []
        for tools_item_data in self.tools:
            tools_item = tools_item_data.to_dict()
            tools.append(tools_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "all": all_,
                "tools": tools,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.connector_allowed_tools_item import ConnectorAllowedToolsItem

        d = dict(src_dict)
        all_ = d.pop("all")

        tools = []
        _tools = d.pop("tools")
        for tools_item_data in _tools:
            tools_item = ConnectorAllowedToolsItem.from_dict(tools_item_data)

            tools.append(tools_item)

        connector_allowed = cls(
            all_=all_,
            tools=tools,
        )

        connector_allowed.additional_properties = d
        return connector_allowed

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

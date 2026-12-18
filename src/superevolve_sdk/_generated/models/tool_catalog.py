from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.tool_summary import ToolSummary


T = TypeVar("T", bound="ToolCatalog")


@_attrs_define
class ToolCatalog:
    """
    Attributes:
        workspace_id (str):
        total (int):
        next_offset (int | None):
        tools (list[ToolSummary]):
    """

    workspace_id: str
    total: int
    next_offset: int | None
    tools: list[ToolSummary]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        workspace_id = self.workspace_id

        total = self.total

        next_offset: int | None
        next_offset = self.next_offset

        tools = []
        for tools_item_data in self.tools:
            tools_item = tools_item_data.to_dict()
            tools.append(tools_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "workspace_id": workspace_id,
                "total": total,
                "next_offset": next_offset,
                "tools": tools,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.tool_summary import ToolSummary

        d = dict(src_dict)
        workspace_id = d.pop("workspace_id")

        total = d.pop("total")

        def _parse_next_offset(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        next_offset = _parse_next_offset(d.pop("next_offset"))

        tools = []
        _tools = d.pop("tools")
        for tools_item_data in _tools:
            tools_item = ToolSummary.from_dict(tools_item_data)

            tools.append(tools_item)

        tool_catalog = cls(
            workspace_id=workspace_id,
            total=total,
            next_offset=next_offset,
            tools=tools,
        )

        tool_catalog.additional_properties = d
        return tool_catalog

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

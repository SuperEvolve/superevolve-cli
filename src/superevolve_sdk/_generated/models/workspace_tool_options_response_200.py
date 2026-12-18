from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.workspace_tool_options_response_200_tools_item import (
        WorkspaceToolOptionsResponse200ToolsItem,
    )


T = TypeVar("T", bound="WorkspaceToolOptionsResponse200")


@_attrs_define
class WorkspaceToolOptionsResponse200:
    """
    Attributes:
        actor (str):
        workspace_id (str):
        total (int):
        next_offset (int | None):
        tools (list[WorkspaceToolOptionsResponse200ToolsItem]):
    """

    actor: str
    workspace_id: str
    total: int
    next_offset: int | None
    tools: list[WorkspaceToolOptionsResponse200ToolsItem]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        actor = self.actor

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
                "actor": actor,
                "workspace_id": workspace_id,
                "total": total,
                "next_offset": next_offset,
                "tools": tools,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.workspace_tool_options_response_200_tools_item import (
            WorkspaceToolOptionsResponse200ToolsItem,
        )

        d = dict(src_dict)
        actor = d.pop("actor")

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
            tools_item = WorkspaceToolOptionsResponse200ToolsItem.from_dict(
                tools_item_data
            )

            tools.append(tools_item)

        workspace_tool_options_response_200 = cls(
            actor=actor,
            workspace_id=workspace_id,
            total=total,
            next_offset=next_offset,
            tools=tools,
        )

        workspace_tool_options_response_200.additional_properties = d
        return workspace_tool_options_response_200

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

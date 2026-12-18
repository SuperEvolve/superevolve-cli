from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="SetWorkspaceToolAccessResponse200")


@_attrs_define
class SetWorkspaceToolAccessResponse200:
    """
    Attributes:
        workspace_id (str):
        actor (str):
        tool (str):
        maximum (int | None):
    """

    workspace_id: str
    actor: str
    tool: str
    maximum: int | None
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        workspace_id = self.workspace_id

        actor = self.actor

        tool = self.tool

        maximum: int | None
        maximum = self.maximum

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "workspace_id": workspace_id,
                "actor": actor,
                "tool": tool,
                "maximum": maximum,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        workspace_id = d.pop("workspace_id")

        actor = d.pop("actor")

        tool = d.pop("tool")

        def _parse_maximum(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        maximum = _parse_maximum(d.pop("maximum"))

        set_workspace_tool_access_response_200 = cls(
            workspace_id=workspace_id,
            actor=actor,
            tool=tool,
            maximum=maximum,
        )

        set_workspace_tool_access_response_200.additional_properties = d
        return set_workspace_tool_access_response_200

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

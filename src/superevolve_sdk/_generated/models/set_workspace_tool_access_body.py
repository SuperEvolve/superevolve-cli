from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define

T = TypeVar("T", bound="SetWorkspaceToolAccessBody")


@_attrs_define
class SetWorkspaceToolAccessBody:
    """
    Attributes:
        actor (str): user:<id> or api_key:<id> within this account
        tool (str):
        maximum (int | None): Per-call cap in microcredits. Null revokes access.
    """

    actor: str
    tool: str
    maximum: int | None

    def to_dict(self) -> dict[str, Any]:
        actor = self.actor

        tool = self.tool

        maximum: int | None
        maximum = self.maximum

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "actor": actor,
                "tool": tool,
                "maximum": maximum,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        actor = d.pop("actor")

        tool = d.pop("tool")

        def _parse_maximum(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        maximum = _parse_maximum(d.pop("maximum"))

        set_workspace_tool_access_body = cls(
            actor=actor,
            tool=tool,
            maximum=maximum,
        )

        return set_workspace_tool_access_body

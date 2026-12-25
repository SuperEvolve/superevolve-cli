from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.tool_catalog_down_item import ToolCatalogDownItem
    from ..models.tool_catalog_platforms_item import ToolCatalogPlatformsItem
    from ..models.tool_summary import ToolSummary


T = TypeVar("T", bound="ToolCatalog")


@_attrs_define
class ToolCatalog:
    """
    Attributes:
        workspace_id (str):
        total (int): How many match. The pages can hold fewer: only the best matches among the suppliers' tools are
            listed, and a narrower q finds the rest.
        next_offset (int | None):
        tools (list[ToolSummary]):
        platforms (list[ToolCatalogPlatformsItem] | Unset): Without q, the platforms the suppliers' tools cover and how
            many tools each has. Name one in q to list them. Absent where the site has no such tools.
        down (list[ToolCatalogDownItem] | Unset): Suppliers' tools that match q but cannot be used right now, because
            their data source is failing. They come back by themselves. Absent when there are none.
        status (str | Unset): Present when something is missing from the listing. The tools listed work.
        missing (list[str] | Unset): What is missing, with status. tool_service is the suppliers' tools, away for the
            moment.
    """

    workspace_id: str
    total: int
    next_offset: int | None
    tools: list[ToolSummary]
    platforms: list[ToolCatalogPlatformsItem] | Unset = UNSET
    down: list[ToolCatalogDownItem] | Unset = UNSET
    status: str | Unset = UNSET
    missing: list[str] | Unset = UNSET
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

        platforms: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.platforms, Unset):
            platforms = []
            for platforms_item_data in self.platforms:
                platforms_item = platforms_item_data.to_dict()
                platforms.append(platforms_item)

        down: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.down, Unset):
            down = []
            for down_item_data in self.down:
                down_item = down_item_data.to_dict()
                down.append(down_item)

        status = self.status

        missing: list[str] | Unset = UNSET
        if not isinstance(self.missing, Unset):
            missing = self.missing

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
        if platforms is not UNSET:
            field_dict["platforms"] = platforms
        if down is not UNSET:
            field_dict["down"] = down
        if status is not UNSET:
            field_dict["status"] = status
        if missing is not UNSET:
            field_dict["missing"] = missing

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.tool_catalog_down_item import ToolCatalogDownItem
        from ..models.tool_catalog_platforms_item import ToolCatalogPlatformsItem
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

        _platforms = d.pop("platforms", UNSET)
        platforms: list[ToolCatalogPlatformsItem] | Unset = UNSET
        if _platforms is not UNSET:
            platforms = []
            for platforms_item_data in _platforms:
                platforms_item = ToolCatalogPlatformsItem.from_dict(platforms_item_data)

                platforms.append(platforms_item)

        _down = d.pop("down", UNSET)
        down: list[ToolCatalogDownItem] | Unset = UNSET
        if _down is not UNSET:
            down = []
            for down_item_data in _down:
                down_item = ToolCatalogDownItem.from_dict(down_item_data)

                down.append(down_item)

        status = d.pop("status", UNSET)

        missing = cast(list[str], d.pop("missing", UNSET))

        tool_catalog = cls(
            workspace_id=workspace_id,
            total=total,
            next_offset=next_offset,
            tools=tools,
            platforms=platforms,
            down=down,
            status=status,
            missing=missing,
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

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="ReadScenarioSnapshotFileResponse200")


@_attrs_define
class ReadScenarioSnapshotFileResponse200:
    """
    Attributes:
        snapshot_id (str):
        path (str):
        size_bytes (int):
        content (str):
    """

    snapshot_id: str
    path: str
    size_bytes: int
    content: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        snapshot_id = self.snapshot_id

        path = self.path

        size_bytes = self.size_bytes

        content = self.content

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "snapshot_id": snapshot_id,
                "path": path,
                "size_bytes": size_bytes,
                "content": content,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        snapshot_id = d.pop("snapshot_id")

        path = d.pop("path")

        size_bytes = d.pop("size_bytes")

        content = d.pop("content")

        read_scenario_snapshot_file_response_200 = cls(
            snapshot_id=snapshot_id,
            path=path,
            size_bytes=size_bytes,
            content=content,
        )

        read_scenario_snapshot_file_response_200.additional_properties = d
        return read_scenario_snapshot_file_response_200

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

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.list_scenario_snapshot_files_response_200_files_item import (
        ListScenarioSnapshotFilesResponse200FilesItem,
    )


T = TypeVar("T", bound="ListScenarioSnapshotFilesResponse200")


@_attrs_define
class ListScenarioSnapshotFilesResponse200:
    """
    Attributes:
        snapshot_id (str):
        commit_number (int):
        files (list[ListScenarioSnapshotFilesResponse200FilesItem]):
    """

    snapshot_id: str
    commit_number: int
    files: list[ListScenarioSnapshotFilesResponse200FilesItem]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        snapshot_id = self.snapshot_id

        commit_number = self.commit_number

        files = []
        for files_item_data in self.files:
            files_item = files_item_data.to_dict()
            files.append(files_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "snapshot_id": snapshot_id,
                "commit_number": commit_number,
                "files": files,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.list_scenario_snapshot_files_response_200_files_item import (
            ListScenarioSnapshotFilesResponse200FilesItem,
        )

        d = dict(src_dict)
        snapshot_id = d.pop("snapshot_id")

        commit_number = d.pop("commit_number")

        files = []
        _files = d.pop("files")
        for files_item_data in _files:
            files_item = ListScenarioSnapshotFilesResponse200FilesItem.from_dict(
                files_item_data
            )

            files.append(files_item)

        list_scenario_snapshot_files_response_200 = cls(
            snapshot_id=snapshot_id,
            commit_number=commit_number,
            files=files,
        )

        list_scenario_snapshot_files_response_200.additional_properties = d
        return list_scenario_snapshot_files_response_200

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

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.diff_scenario_snapshots_response_200_files_item import (
        DiffScenarioSnapshotsResponse200FilesItem,
    )


T = TypeVar("T", bound="DiffScenarioSnapshotsResponse200")


@_attrs_define
class DiffScenarioSnapshotsResponse200:
    """
    Attributes:
        from_snapshot_id (None | str):
        to_snapshot_id (str):
        files (list[DiffScenarioSnapshotsResponse200FilesItem]):
    """

    from_snapshot_id: None | str
    to_snapshot_id: str
    files: list[DiffScenarioSnapshotsResponse200FilesItem]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from_snapshot_id: None | str
        from_snapshot_id = self.from_snapshot_id

        to_snapshot_id = self.to_snapshot_id

        files = []
        for files_item_data in self.files:
            files_item = files_item_data.to_dict()
            files.append(files_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "from_snapshot_id": from_snapshot_id,
                "to_snapshot_id": to_snapshot_id,
                "files": files,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.diff_scenario_snapshots_response_200_files_item import (
            DiffScenarioSnapshotsResponse200FilesItem,
        )

        d = dict(src_dict)

        def _parse_from_snapshot_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        from_snapshot_id = _parse_from_snapshot_id(d.pop("from_snapshot_id"))

        to_snapshot_id = d.pop("to_snapshot_id")

        files = []
        _files = d.pop("files")
        for files_item_data in _files:
            files_item = DiffScenarioSnapshotsResponse200FilesItem.from_dict(
                files_item_data
            )

            files.append(files_item)

        diff_scenario_snapshots_response_200 = cls(
            from_snapshot_id=from_snapshot_id,
            to_snapshot_id=to_snapshot_id,
            files=files,
        )

        diff_scenario_snapshots_response_200.additional_properties = d
        return diff_scenario_snapshots_response_200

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

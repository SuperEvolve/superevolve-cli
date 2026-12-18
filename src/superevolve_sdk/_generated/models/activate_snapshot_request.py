from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

T = TypeVar("T", bound="ActivateSnapshotRequest")


@_attrs_define
class ActivateSnapshotRequest:
    """
    Attributes:
        snapshot_id (str):
    """

    snapshot_id: str

    def to_dict(self) -> dict[str, Any]:
        snapshot_id = self.snapshot_id

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "snapshot_id": snapshot_id,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        snapshot_id = d.pop("snapshot_id")

        activate_snapshot_request = cls(
            snapshot_id=snapshot_id,
        )

        return activate_snapshot_request

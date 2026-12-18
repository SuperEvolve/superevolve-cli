from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="BenchmarkTaskDetailVersionsItem")


@_attrs_define
class BenchmarkTaskDetailVersionsItem:
    """
    Attributes:
        version_id (str):
        version (int):
        digest (str):
        created_at (datetime.datetime): When this version of the evaluation set was registered
    """

    version_id: str
    version: int
    digest: str
    created_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        version_id = self.version_id

        version = self.version

        digest = self.digest

        created_at = self.created_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "version_id": version_id,
                "version": version,
                "digest": digest,
                "created_at": created_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        version_id = d.pop("version_id")

        version = d.pop("version")

        digest = d.pop("digest")

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        benchmark_task_detail_versions_item = cls(
            version_id=version_id,
            version=version,
            digest=digest,
            created_at=created_at,
        )

        benchmark_task_detail_versions_item.additional_properties = d
        return benchmark_task_detail_versions_item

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

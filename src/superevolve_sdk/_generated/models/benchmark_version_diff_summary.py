from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="BenchmarkVersionDiffSummary")


@_attrs_define
class BenchmarkVersionDiffSummary:
    """
    Attributes:
        added (int):
        removed (int):
        modified (int):
        unchanged (int):
    """

    added: int
    removed: int
    modified: int
    unchanged: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        added = self.added

        removed = self.removed

        modified = self.modified

        unchanged = self.unchanged

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "added": added,
                "removed": removed,
                "modified": modified,
                "unchanged": unchanged,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        added = d.pop("added")

        removed = d.pop("removed")

        modified = d.pop("modified")

        unchanged = d.pop("unchanged")

        benchmark_version_diff_summary = cls(
            added=added,
            removed=removed,
            modified=modified,
            unchanged=unchanged,
        )

        benchmark_version_diff_summary.additional_properties = d
        return benchmark_version_diff_summary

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

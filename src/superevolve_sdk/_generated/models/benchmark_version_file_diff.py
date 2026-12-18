from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.diff_line import DiffLine


T = TypeVar("T", bound="BenchmarkVersionFileDiff")


@_attrs_define
class BenchmarkVersionFileDiff:
    """
    Attributes:
        path (str):
        status (str):
        binary (bool):
        truncated (bool):
        additions (int):
        deletions (int):
        lines (list[DiffLine]):
    """

    path: str
    status: str
    binary: bool
    truncated: bool
    additions: int
    deletions: int
    lines: list[DiffLine]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        path = self.path

        status = self.status

        binary = self.binary

        truncated = self.truncated

        additions = self.additions

        deletions = self.deletions

        lines = []
        for lines_item_data in self.lines:
            lines_item = lines_item_data.to_dict()
            lines.append(lines_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "path": path,
                "status": status,
                "binary": binary,
                "truncated": truncated,
                "additions": additions,
                "deletions": deletions,
                "lines": lines,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.diff_line import DiffLine

        d = dict(src_dict)
        path = d.pop("path")

        status = d.pop("status")

        binary = d.pop("binary")

        truncated = d.pop("truncated")

        additions = d.pop("additions")

        deletions = d.pop("deletions")

        lines = []
        _lines = d.pop("lines")
        for lines_item_data in _lines:
            lines_item = DiffLine.from_dict(lines_item_data)

            lines.append(lines_item)

        benchmark_version_file_diff = cls(
            path=path,
            status=status,
            binary=binary,
            truncated=truncated,
            additions=additions,
            deletions=deletions,
            lines=lines,
        )

        benchmark_version_file_diff.additional_properties = d
        return benchmark_version_file_diff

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

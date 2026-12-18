from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.benchmark_task_diff_files_item import BenchmarkTaskDiffFilesItem
    from ..models.benchmark_task_revision import BenchmarkTaskRevision


T = TypeVar("T", bound="BenchmarkTaskDiff")


@_attrs_define
class BenchmarkTaskDiff:
    """
    Attributes:
        from_ (BenchmarkTaskRevision):
        to (BenchmarkTaskRevision):
        files (list[BenchmarkTaskDiffFilesItem]):
    """

    from_: BenchmarkTaskRevision
    to: BenchmarkTaskRevision
    files: list[BenchmarkTaskDiffFilesItem]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from_ = self.from_.to_dict()

        to = self.to.to_dict()

        files = []
        for files_item_data in self.files:
            files_item = files_item_data.to_dict()
            files.append(files_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "from": from_,
                "to": to,
                "files": files,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.benchmark_task_diff_files_item import BenchmarkTaskDiffFilesItem
        from ..models.benchmark_task_revision import BenchmarkTaskRevision

        d = dict(src_dict)
        from_ = BenchmarkTaskRevision.from_dict(d.pop("from"))

        to = BenchmarkTaskRevision.from_dict(d.pop("to"))

        files = []
        _files = d.pop("files")
        for files_item_data in _files:
            files_item = BenchmarkTaskDiffFilesItem.from_dict(files_item_data)

            files.append(files_item)

        benchmark_task_diff = cls(
            from_=from_,
            to=to,
            files=files,
        )

        benchmark_task_diff.additional_properties = d
        return benchmark_task_diff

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

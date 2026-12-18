from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.benchmark_version_file_diff import BenchmarkVersionFileDiff


T = TypeVar("T", bound="BenchmarkVersionTaskDiff")


@_attrs_define
class BenchmarkVersionTaskDiff:
    """
    Attributes:
        task_id (str):
        split (str):
        status (str):
        title (str):
        additions (int):
        deletions (int):
        files (list[BenchmarkVersionFileDiff]):
    """

    task_id: str
    split: str
    status: str
    title: str
    additions: int
    deletions: int
    files: list[BenchmarkVersionFileDiff]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        task_id = self.task_id

        split = self.split

        status = self.status

        title = self.title

        additions = self.additions

        deletions = self.deletions

        files = []
        for files_item_data in self.files:
            files_item = files_item_data.to_dict()
            files.append(files_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "task_id": task_id,
                "split": split,
                "status": status,
                "title": title,
                "additions": additions,
                "deletions": deletions,
                "files": files,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.benchmark_version_file_diff import BenchmarkVersionFileDiff

        d = dict(src_dict)
        task_id = d.pop("task_id")

        split = d.pop("split")

        status = d.pop("status")

        title = d.pop("title")

        additions = d.pop("additions")

        deletions = d.pop("deletions")

        files = []
        _files = d.pop("files")
        for files_item_data in _files:
            files_item = BenchmarkVersionFileDiff.from_dict(files_item_data)

            files.append(files_item)

        benchmark_version_task_diff = cls(
            task_id=task_id,
            split=split,
            status=status,
            title=title,
            additions=additions,
            deletions=deletions,
            files=files,
        )

        benchmark_version_task_diff.additional_properties = d
        return benchmark_version_task_diff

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

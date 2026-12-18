from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.benchmark_version_diff_from import BenchmarkVersionDiffFrom
    from ..models.benchmark_version_diff_summary import BenchmarkVersionDiffSummary
    from ..models.benchmark_version_diff_to import BenchmarkVersionDiffTo
    from ..models.benchmark_version_task_diff import BenchmarkVersionTaskDiff


T = TypeVar("T", bound="BenchmarkVersionDiff")


@_attrs_define
class BenchmarkVersionDiff:
    """
    Attributes:
        benchmark (str):
        from_ (BenchmarkVersionDiffFrom):
        to (BenchmarkVersionDiffTo):
        summary (BenchmarkVersionDiffSummary):
        truncated_tasks (bool):
        tasks (list[BenchmarkVersionTaskDiff]):
    """

    benchmark: str
    from_: BenchmarkVersionDiffFrom
    to: BenchmarkVersionDiffTo
    summary: BenchmarkVersionDiffSummary
    truncated_tasks: bool
    tasks: list[BenchmarkVersionTaskDiff]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        benchmark = self.benchmark

        from_ = self.from_.to_dict()

        to = self.to.to_dict()

        summary = self.summary.to_dict()

        truncated_tasks = self.truncated_tasks

        tasks = []
        for tasks_item_data in self.tasks:
            tasks_item = tasks_item_data.to_dict()
            tasks.append(tasks_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "benchmark": benchmark,
                "from": from_,
                "to": to,
                "summary": summary,
                "truncated_tasks": truncated_tasks,
                "tasks": tasks,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.benchmark_version_diff_from import BenchmarkVersionDiffFrom
        from ..models.benchmark_version_diff_summary import BenchmarkVersionDiffSummary
        from ..models.benchmark_version_diff_to import BenchmarkVersionDiffTo
        from ..models.benchmark_version_task_diff import BenchmarkVersionTaskDiff

        d = dict(src_dict)
        benchmark = d.pop("benchmark")

        from_ = BenchmarkVersionDiffFrom.from_dict(d.pop("from"))

        to = BenchmarkVersionDiffTo.from_dict(d.pop("to"))

        summary = BenchmarkVersionDiffSummary.from_dict(d.pop("summary"))

        truncated_tasks = d.pop("truncated_tasks")

        tasks = []
        _tasks = d.pop("tasks")
        for tasks_item_data in _tasks:
            tasks_item = BenchmarkVersionTaskDiff.from_dict(tasks_item_data)

            tasks.append(tasks_item)

        benchmark_version_diff = cls(
            benchmark=benchmark,
            from_=from_,
            to=to,
            summary=summary,
            truncated_tasks=truncated_tasks,
            tasks=tasks,
        )

        benchmark_version_diff.additional_properties = d
        return benchmark_version_diff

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

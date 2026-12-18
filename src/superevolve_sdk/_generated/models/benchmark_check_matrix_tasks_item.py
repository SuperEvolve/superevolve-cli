from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.benchmark_check_matrix_tasks_item_checks import (
        BenchmarkCheckMatrixTasksItemChecks,
    )


T = TypeVar("T", bound="BenchmarkCheckMatrixTasksItem")


@_attrs_define
class BenchmarkCheckMatrixTasksItem:
    """
    Attributes:
        task_id (str):
        split (str):
        title (str):
        summary (None | str):
        checks (BenchmarkCheckMatrixTasksItemChecks):
    """

    task_id: str
    split: str
    title: str
    summary: None | str
    checks: BenchmarkCheckMatrixTasksItemChecks
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        task_id = self.task_id

        split = self.split

        title = self.title

        summary: None | str
        summary = self.summary

        checks = self.checks.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "task_id": task_id,
                "split": split,
                "title": title,
                "summary": summary,
                "checks": checks,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.benchmark_check_matrix_tasks_item_checks import (
            BenchmarkCheckMatrixTasksItemChecks,
        )

        d = dict(src_dict)
        task_id = d.pop("task_id")

        split = d.pop("split")

        title = d.pop("title")

        def _parse_summary(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        summary = _parse_summary(d.pop("summary"))

        checks = BenchmarkCheckMatrixTasksItemChecks.from_dict(d.pop("checks"))

        benchmark_check_matrix_tasks_item = cls(
            task_id=task_id,
            split=split,
            title=title,
            summary=summary,
            checks=checks,
        )

        benchmark_check_matrix_tasks_item.additional_properties = d
        return benchmark_check_matrix_tasks_item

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

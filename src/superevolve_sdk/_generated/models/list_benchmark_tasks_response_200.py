from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.list_benchmark_tasks_response_200_items_item import (
        ListBenchmarkTasksResponse200ItemsItem,
    )


T = TypeVar("T", bound="ListBenchmarkTasksResponse200")


@_attrs_define
class ListBenchmarkTasksResponse200:
    """
    Attributes:
        benchmark (str):
        version (int):
        split (None | str):
        count (int):
        tasks (list[str]):
        splits (list[str] | Unset):
        items (list[ListBenchmarkTasksResponse200ItemsItem] | Unset):
    """

    benchmark: str
    version: int
    split: None | str
    count: int
    tasks: list[str]
    splits: list[str] | Unset = UNSET
    items: list[ListBenchmarkTasksResponse200ItemsItem] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        benchmark = self.benchmark

        version = self.version

        split: None | str
        split = self.split

        count = self.count

        tasks = self.tasks

        splits: list[str] | Unset = UNSET
        if not isinstance(self.splits, Unset):
            splits = self.splits

        items: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.items, Unset):
            items = []
            for items_item_data in self.items:
                items_item = items_item_data.to_dict()
                items.append(items_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "benchmark": benchmark,
                "version": version,
                "split": split,
                "count": count,
                "tasks": tasks,
            }
        )
        if splits is not UNSET:
            field_dict["splits"] = splits
        if items is not UNSET:
            field_dict["items"] = items

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.list_benchmark_tasks_response_200_items_item import (
            ListBenchmarkTasksResponse200ItemsItem,
        )

        d = dict(src_dict)
        benchmark = d.pop("benchmark")

        version = d.pop("version")

        def _parse_split(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        split = _parse_split(d.pop("split"))

        count = d.pop("count")

        tasks = cast(list[str], d.pop("tasks"))

        splits = cast(list[str], d.pop("splits", UNSET))

        _items = d.pop("items", UNSET)
        items: list[ListBenchmarkTasksResponse200ItemsItem] | Unset = UNSET
        if _items is not UNSET:
            items = []
            for items_item_data in _items:
                items_item = ListBenchmarkTasksResponse200ItemsItem.from_dict(
                    items_item_data
                )

                items.append(items_item)

        list_benchmark_tasks_response_200 = cls(
            benchmark=benchmark,
            version=version,
            split=split,
            count=count,
            tasks=tasks,
            splits=splits,
            items=items,
        )

        list_benchmark_tasks_response_200.additional_properties = d
        return list_benchmark_tasks_response_200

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

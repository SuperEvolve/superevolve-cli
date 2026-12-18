from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.list_benchmark_tasks_response_200_items_item_metadata import (
        ListBenchmarkTasksResponse200ItemsItemMetadata,
    )


T = TypeVar("T", bound="ListBenchmarkTasksResponse200ItemsItem")


@_attrs_define
class ListBenchmarkTasksResponse200ItemsItem:
    """
    Attributes:
        task_id (str):
        split (str):
        digest (str | Unset):
        metadata (ListBenchmarkTasksResponse200ItemsItemMetadata | Unset):
    """

    task_id: str
    split: str
    digest: str | Unset = UNSET
    metadata: ListBenchmarkTasksResponse200ItemsItemMetadata | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        task_id = self.task_id

        split = self.split

        digest = self.digest

        metadata: dict[str, Any] | Unset = UNSET
        if not isinstance(self.metadata, Unset):
            metadata = self.metadata.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "task_id": task_id,
                "split": split,
            }
        )
        if digest is not UNSET:
            field_dict["digest"] = digest
        if metadata is not UNSET:
            field_dict["metadata"] = metadata

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.list_benchmark_tasks_response_200_items_item_metadata import (
            ListBenchmarkTasksResponse200ItemsItemMetadata,
        )

        d = dict(src_dict)
        task_id = d.pop("task_id")

        split = d.pop("split")

        digest = d.pop("digest", UNSET)

        _metadata = d.pop("metadata", UNSET)
        metadata: ListBenchmarkTasksResponse200ItemsItemMetadata | Unset
        if isinstance(_metadata, Unset):
            metadata = UNSET
        else:
            metadata = ListBenchmarkTasksResponse200ItemsItemMetadata.from_dict(
                _metadata
            )

        list_benchmark_tasks_response_200_items_item = cls(
            task_id=task_id,
            split=split,
            digest=digest,
            metadata=metadata,
        )

        list_benchmark_tasks_response_200_items_item.additional_properties = d
        return list_benchmark_tasks_response_200_items_item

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

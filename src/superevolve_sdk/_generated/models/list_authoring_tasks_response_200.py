from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.list_authoring_tasks_response_200_tasks_item import (
        ListAuthoringTasksResponse200TasksItem,
    )


T = TypeVar("T", bound="ListAuthoringTasksResponse200")


@_attrs_define
class ListAuthoringTasksResponse200:
    """
    Attributes:
        job_id (str):
        revision (int):
        tasks (list[ListAuthoringTasksResponse200TasksItem]):
        target_count (int):
        ready_count (int):
    """

    job_id: str
    revision: int
    tasks: list[ListAuthoringTasksResponse200TasksItem]
    target_count: int
    ready_count: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        job_id = self.job_id

        revision = self.revision

        tasks = []
        for tasks_item_data in self.tasks:
            tasks_item = tasks_item_data.to_dict()
            tasks.append(tasks_item)

        target_count = self.target_count

        ready_count = self.ready_count

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "job_id": job_id,
                "revision": revision,
                "tasks": tasks,
                "target_count": target_count,
                "ready_count": ready_count,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.list_authoring_tasks_response_200_tasks_item import (
            ListAuthoringTasksResponse200TasksItem,
        )

        d = dict(src_dict)
        job_id = d.pop("job_id")

        revision = d.pop("revision")

        tasks = []
        _tasks = d.pop("tasks")
        for tasks_item_data in _tasks:
            tasks_item = ListAuthoringTasksResponse200TasksItem.from_dict(
                tasks_item_data
            )

            tasks.append(tasks_item)

        target_count = d.pop("target_count")

        ready_count = d.pop("ready_count")

        list_authoring_tasks_response_200 = cls(
            job_id=job_id,
            revision=revision,
            tasks=tasks,
            target_count=target_count,
            ready_count=ready_count,
        )

        list_authoring_tasks_response_200.additional_properties = d
        return list_authoring_tasks_response_200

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

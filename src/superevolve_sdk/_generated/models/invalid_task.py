from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="InvalidTask")


@_attrs_define
class InvalidTask:
    """
    Attributes:
        task_id (str):
        error (str):
        check_id (str | Unset): With `check_required`, the task's check still running, to wait for (getCheck) rather
            than check again.
    """

    task_id: str
    error: str
    check_id: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        task_id = self.task_id

        error = self.error

        check_id = self.check_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "task_id": task_id,
                "error": error,
            }
        )
        if check_id is not UNSET:
            field_dict["check_id"] = check_id

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        task_id = d.pop("task_id")

        error = d.pop("error")

        check_id = d.pop("check_id", UNSET)

        invalid_task = cls(
            task_id=task_id,
            error=error,
            check_id=check_id,
        )

        invalid_task.additional_properties = d
        return invalid_task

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

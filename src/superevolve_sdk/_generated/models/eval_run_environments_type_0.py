from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="EvalRunEnvironmentsType0")


@_attrs_define
class EvalRunEnvironmentsType0:
    """The task images the run's tasks start from (one per distinct build part of their Dockerfiles; a task without a
    Dockerfile needs none), and how many are ready or being built as the service last saw them. Null until the service
    has looked at them.

        Attributes:
            total (int):
            ready (int):
            building (int):
    """

    total: int
    ready: int
    building: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        total = self.total

        ready = self.ready

        building = self.building

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "total": total,
                "ready": ready,
                "building": building,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        total = d.pop("total")

        ready = d.pop("ready")

        building = d.pop("building")

        eval_run_environments_type_0 = cls(
            total=total,
            ready=ready,
            building=building,
        )

        eval_run_environments_type_0.additional_properties = d
        return eval_run_environments_type_0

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

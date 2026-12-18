from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.task_check_detail import TaskCheckDetail


T = TypeVar("T", bound="BenchmarkCheckMatrixTasksItemChecks")


@_attrs_define
class BenchmarkCheckMatrixTasksItemChecks:
    """
    Attributes:
        static (TaskCheckDetail):
        sandbox (TaskCheckDetail):
        rollout (TaskCheckDetail):
        agent (TaskCheckDetail):
    """

    static: TaskCheckDetail
    sandbox: TaskCheckDetail
    rollout: TaskCheckDetail
    agent: TaskCheckDetail
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        static = self.static.to_dict()

        sandbox = self.sandbox.to_dict()

        rollout = self.rollout.to_dict()

        agent = self.agent.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "static": static,
                "sandbox": sandbox,
                "rollout": rollout,
                "agent": agent,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.task_check_detail import TaskCheckDetail

        d = dict(src_dict)
        static = TaskCheckDetail.from_dict(d.pop("static"))

        sandbox = TaskCheckDetail.from_dict(d.pop("sandbox"))

        rollout = TaskCheckDetail.from_dict(d.pop("rollout"))

        agent = TaskCheckDetail.from_dict(d.pop("agent"))

        benchmark_check_matrix_tasks_item_checks = cls(
            static=static,
            sandbox=sandbox,
            rollout=rollout,
            agent=agent,
        )

        benchmark_check_matrix_tasks_item_checks.additional_properties = d
        return benchmark_check_matrix_tasks_item_checks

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

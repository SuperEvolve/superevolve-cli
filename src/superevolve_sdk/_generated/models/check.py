from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.checked_task import CheckedTask


T = TypeVar("T", bound="Check")


@_attrs_define
class Check:
    """
    Attributes:
        check_id (str):
        state (str): `running` until every run of the check has ended, then `ended`.
        oracle_min_score (float): The least oracle reward a task with a reference solution passes with.
        nop_run_id (str):
        oracle_run_id (None | str): Null when no task of the check has a reference solution.
        tasks (list[CheckedTask]):
        created_at (datetime.datetime):
    """

    check_id: str
    state: str
    oracle_min_score: float
    nop_run_id: str
    oracle_run_id: None | str
    tasks: list[CheckedTask]
    created_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        check_id = self.check_id

        state = self.state

        oracle_min_score = self.oracle_min_score

        nop_run_id = self.nop_run_id

        oracle_run_id: None | str
        oracle_run_id = self.oracle_run_id

        tasks = []
        for tasks_item_data in self.tasks:
            tasks_item = tasks_item_data.to_dict()
            tasks.append(tasks_item)

        created_at = self.created_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "check_id": check_id,
                "state": state,
                "oracle_min_score": oracle_min_score,
                "nop_run_id": nop_run_id,
                "oracle_run_id": oracle_run_id,
                "tasks": tasks,
                "created_at": created_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.checked_task import CheckedTask

        d = dict(src_dict)
        check_id = d.pop("check_id")

        state = d.pop("state")

        oracle_min_score = d.pop("oracle_min_score")

        nop_run_id = d.pop("nop_run_id")

        def _parse_oracle_run_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        oracle_run_id = _parse_oracle_run_id(d.pop("oracle_run_id"))

        tasks = []
        _tasks = d.pop("tasks")
        for tasks_item_data in _tasks:
            tasks_item = CheckedTask.from_dict(tasks_item_data)

            tasks.append(tasks_item)

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        check = cls(
            check_id=check_id,
            state=state,
            oracle_min_score=oracle_min_score,
            nop_run_id=nop_run_id,
            oracle_run_id=oracle_run_id,
            tasks=tasks,
            created_at=created_at,
        )

        check.additional_properties = d
        return check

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

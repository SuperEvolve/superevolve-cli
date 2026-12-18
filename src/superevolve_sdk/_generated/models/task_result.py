from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="TaskResult")


@_attrs_define
class TaskResult:
    """A background task's result, kept in the session that started it.

    Attributes:
        type_ (str):
        kind (str):
        task_id (str):
        state (str):
        scenario_id (None | str): The scenario of an evolution run or an acceptance; null for an evaluation run, an
            authoring job, and a run the engine lost.
        summary (str): One sentence for the member, of plain fields, without ids or codes.
        settled_at (datetime.datetime):
        questions (list[str] | Unset): Questions for the member to answer on the original AutoBench job when input is
            required.
    """

    type_: str
    kind: str
    task_id: str
    state: str
    scenario_id: None | str
    summary: str
    settled_at: datetime.datetime
    questions: list[str] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        type_ = self.type_

        kind = self.kind

        task_id = self.task_id

        state = self.state

        scenario_id: None | str
        scenario_id = self.scenario_id

        summary = self.summary

        settled_at = self.settled_at.isoformat()

        questions: list[str] | Unset = UNSET
        if not isinstance(self.questions, Unset):
            questions = self.questions

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "type": type_,
                "kind": kind,
                "task_id": task_id,
                "state": state,
                "scenario_id": scenario_id,
                "summary": summary,
                "settled_at": settled_at,
            }
        )
        if questions is not UNSET:
            field_dict["questions"] = questions

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        type_ = d.pop("type")

        kind = d.pop("kind")

        task_id = d.pop("task_id")

        state = d.pop("state")

        def _parse_scenario_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        scenario_id = _parse_scenario_id(d.pop("scenario_id"))

        summary = d.pop("summary")

        settled_at = datetime.datetime.fromisoformat(d.pop("settled_at"))

        questions = cast(list[str], d.pop("questions", UNSET))

        task_result = cls(
            type_=type_,
            kind=kind,
            task_id=task_id,
            state=state,
            scenario_id=scenario_id,
            summary=summary,
            settled_at=settled_at,
            questions=questions,
        )

        task_result.additional_properties = d
        return task_result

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

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="CheckedTask")


@_attrs_define
class CheckedTask:
    """
    Attributes:
        task_id (str):
        nop (float | None): Doing nothing's reward; null until its trial has one.
        oracle (float | None): The reference solution's reward; null until its trial has one, or without a solution.
        solution (bool): Whether the task has solution/solve.sh, which the oracle run runs.
        verdict (None | str): Null until the runs judging the task have ended.
        passed (bool): The verdict is `passed` or `no_solution`, which let the task join a benchmark.
        error (None | str): With verdict `error` or `not_run`, which run and what went wrong.
    """

    task_id: str
    nop: float | None
    oracle: float | None
    solution: bool
    verdict: None | str
    passed: bool
    error: None | str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        task_id = self.task_id

        nop: float | None
        nop = self.nop

        oracle: float | None
        oracle = self.oracle

        solution = self.solution

        verdict: None | str
        verdict = self.verdict

        passed = self.passed

        error: None | str
        error = self.error

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "task_id": task_id,
                "nop": nop,
                "oracle": oracle,
                "solution": solution,
                "verdict": verdict,
                "passed": passed,
                "error": error,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        task_id = d.pop("task_id")

        def _parse_nop(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        nop = _parse_nop(d.pop("nop"))

        def _parse_oracle(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        oracle = _parse_oracle(d.pop("oracle"))

        solution = d.pop("solution")

        def _parse_verdict(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        verdict = _parse_verdict(d.pop("verdict"))

        passed = d.pop("passed")

        def _parse_error(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        error = _parse_error(d.pop("error"))

        checked_task = cls(
            task_id=task_id,
            nop=nop,
            oracle=oracle,
            solution=solution,
            verdict=verdict,
            passed=passed,
            error=error,
        )

        checked_task.additional_properties = d
        return checked_task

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

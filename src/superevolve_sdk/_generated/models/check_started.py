from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.eval_run import EvalRun


T = TypeVar("T", bound="CheckStarted")


@_attrs_define
class CheckStarted:
    """
    Attributes:
        check_id (str): The check, as getCheck answers it.
        tasks (list[str]): The task ids checked, in order.
        without_solution (list[str]): The tasks without solution/solve.sh, which the oracle run leaves out.
        nop (EvalRun):
        oracle (EvalRun | None):
    """

    check_id: str
    tasks: list[str]
    without_solution: list[str]
    nop: EvalRun
    oracle: EvalRun | None
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.eval_run import EvalRun

        check_id = self.check_id

        tasks = self.tasks

        without_solution = self.without_solution

        nop = self.nop.to_dict()

        oracle: dict[str, Any] | None
        if isinstance(self.oracle, EvalRun):
            oracle = self.oracle.to_dict()
        else:
            oracle = self.oracle

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "check_id": check_id,
                "tasks": tasks,
                "without_solution": without_solution,
                "nop": nop,
                "oracle": oracle,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.eval_run import EvalRun

        d = dict(src_dict)
        check_id = d.pop("check_id")

        tasks = cast(list[str], d.pop("tasks"))

        without_solution = cast(list[str], d.pop("without_solution"))

        nop = EvalRun.from_dict(d.pop("nop"))

        def _parse_oracle(data: object) -> EvalRun | None:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                oracle_type_1 = EvalRun.from_dict(data)

                return oracle_type_1
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(EvalRun | None, data)

        oracle = _parse_oracle(d.pop("oracle"))

        check_started = cls(
            check_id=check_id,
            tasks=tasks,
            without_solution=without_solution,
            nop=nop,
            oracle=oracle,
        )

        check_started.additional_properties = d
        return check_started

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

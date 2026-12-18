from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.eval_run import EvalRun


T = TypeVar("T", bound="ListEvalRunsResponse200")


@_attrs_define
class ListEvalRunsResponse200:
    """
    Attributes:
        eval_runs (list[EvalRun]):
    """

    eval_runs: list[EvalRun]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        eval_runs = []
        for eval_runs_item_data in self.eval_runs:
            eval_runs_item = eval_runs_item_data.to_dict()
            eval_runs.append(eval_runs_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "eval_runs": eval_runs,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.eval_run import EvalRun

        d = dict(src_dict)
        eval_runs = []
        _eval_runs = d.pop("eval_runs")
        for eval_runs_item_data in _eval_runs:
            eval_runs_item = EvalRun.from_dict(eval_runs_item_data)

            eval_runs.append(eval_runs_item)

        list_eval_runs_response_200 = cls(
            eval_runs=eval_runs,
        )

        list_eval_runs_response_200.additional_properties = d
        return list_eval_runs_response_200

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

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="EvalRunUsageModelCredits")


@_attrs_define
class EvalRunUsageModelCredits:
    """At settlement, customer credits debited for agent and verifier model calls, including retries and excluding sandbox
    time. Count is the number of distinct tasks with model receipts, not the number of calls or all selected tasks. Sum
    is null and count is zero without model receipts. No USD conversion.

        Attributes:
            sum_ (float | None):
            count (int):
    """

    sum_: float | None
    count: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        sum_: float | None
        sum_ = self.sum_

        count = self.count

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "sum": sum_,
                "count": count,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)

        def _parse_sum_(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        sum_ = _parse_sum_(d.pop("sum"))

        count = d.pop("count")

        eval_run_usage_model_credits = cls(
            sum_=sum_,
            count=count,
        )

        eval_run_usage_model_credits.additional_properties = d
        return eval_run_usage_model_credits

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

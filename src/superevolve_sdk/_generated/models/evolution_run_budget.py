from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="EvolutionRunBudget")


@_attrs_define
class EvolutionRunBudget:
    """The run's two orthogonal limits: `max_proposals` (candidate harnesses admitted into outer `dev` validation; baseline
    Gen-0 certification and guardrail rejections cost 0) and `max_trials` (training-instance trials across the entire
    run; a harness and task the run already measured cost 0, and failed/infra_error trials are refunded).

        Attributes:
            max_proposals (int): The candidate harnesses the run may send into outer validation; 0 on a scoring-only run
            max_trials (int): The training-instance trials the run may consume on train
    """

    max_proposals: int
    max_trials: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        max_proposals = self.max_proposals

        max_trials = self.max_trials

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "max_proposals": max_proposals,
                "max_trials": max_trials,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        max_proposals = d.pop("max_proposals")

        max_trials = d.pop("max_trials")

        evolution_run_budget = cls(
            max_proposals=max_proposals,
            max_trials=max_trials,
        )

        evolution_run_budget.additional_properties = d
        return evolution_run_budget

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

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="EvolutionRunSpent")


@_attrs_define
class EvolutionRunSpent:
    """What the run has used across settled steps: outer-validated proposals, training trials, and customer credits debited
    for settled evaluations.

        Attributes:
            proposals (int): Candidate harnesses admitted into outer validation so far
            trials (int): Training-instance trials consumed on train so far
            charged_credits (float | None | Unset): User credits debited across settled evaluations, null when incomplete
    """

    proposals: int
    trials: int
    charged_credits: float | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        proposals = self.proposals

        trials = self.trials

        charged_credits: float | None | Unset
        if isinstance(self.charged_credits, Unset):
            charged_credits = UNSET
        else:
            charged_credits = self.charged_credits

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "proposals": proposals,
                "trials": trials,
            }
        )
        if charged_credits is not UNSET:
            field_dict["charged_credits"] = charged_credits

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        proposals = d.pop("proposals")

        trials = d.pop("trials")

        def _parse_charged_credits(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        charged_credits = _parse_charged_credits(d.pop("charged_credits", UNSET))

        evolution_run_spent = cls(
            proposals=proposals,
            trials=trials,
            charged_credits=charged_credits,
        )

        evolution_run_spent.additional_properties = d
        return evolution_run_spent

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

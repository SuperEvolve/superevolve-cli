from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="StartEvolutionRunRequestBudget")


@_attrs_define
class StartEvolutionRunRequestBudget:
    """
    Attributes:
        max_proposals (int | Unset): Maximum candidate harnesses admitted into outer validation across the run. 0 is a
            scoring-only run: the scenario's head is scored on the benchmark and nothing is proposed
        max_trials (int | Unset): Maximum training-instance trials across the run
    """

    max_proposals: int | Unset = UNSET
    max_trials: int | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        max_proposals = self.max_proposals

        max_trials = self.max_trials

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if max_proposals is not UNSET:
            field_dict["max_proposals"] = max_proposals
        if max_trials is not UNSET:
            field_dict["max_trials"] = max_trials

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        max_proposals = d.pop("max_proposals", UNSET)

        max_trials = d.pop("max_trials", UNSET)

        start_evolution_run_request_budget = cls(
            max_proposals=max_proposals,
            max_trials=max_trials,
        )

        return start_evolution_run_request_budget

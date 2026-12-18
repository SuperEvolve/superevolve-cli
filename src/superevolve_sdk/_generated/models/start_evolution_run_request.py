from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.start_evolution_run_request_effort import StartEvolutionRunRequestEffort
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.start_evolution_run_request_budget import (
        StartEvolutionRunRequestBudget,
    )
    from ..models.start_evolution_run_request_config import (
        StartEvolutionRunRequestConfig,
    )


T = TypeVar("T", bound="StartEvolutionRunRequest")


@_attrs_define
class StartEvolutionRunRequest:
    """
    Attributes:
        scenario_id (str):
        effort (StartEvolutionRunRequestEffort): Molt uses meta_harness with 1, 3 or 5 branches. The default
            proposal/trial budgets are fast 4/50, balanced 10/100 and deep 30/300.
        objective (str | Unset):
        budget (StartEvolutionRunRequestBudget | Unset):
        config (StartEvolutionRunRequestConfig | Unset):
    """

    scenario_id: str
    effort: StartEvolutionRunRequestEffort
    objective: str | Unset = UNSET
    budget: StartEvolutionRunRequestBudget | Unset = UNSET
    config: StartEvolutionRunRequestConfig | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        scenario_id = self.scenario_id

        effort = self.effort.value

        objective = self.objective

        budget: dict[str, Any] | Unset = UNSET
        if not isinstance(self.budget, Unset):
            budget = self.budget.to_dict()

        config: dict[str, Any] | Unset = UNSET
        if not isinstance(self.config, Unset):
            config = self.config.to_dict()

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "scenario_id": scenario_id,
                "effort": effort,
            }
        )
        if objective is not UNSET:
            field_dict["objective"] = objective
        if budget is not UNSET:
            field_dict["budget"] = budget
        if config is not UNSET:
            field_dict["config"] = config

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.start_evolution_run_request_budget import (
            StartEvolutionRunRequestBudget,
        )
        from ..models.start_evolution_run_request_config import (
            StartEvolutionRunRequestConfig,
        )

        d = dict(src_dict)
        scenario_id = d.pop("scenario_id")

        effort = StartEvolutionRunRequestEffort(d.pop("effort"))

        objective = d.pop("objective", UNSET)

        _budget = d.pop("budget", UNSET)
        budget: StartEvolutionRunRequestBudget | Unset
        if isinstance(_budget, Unset):
            budget = UNSET
        else:
            budget = StartEvolutionRunRequestBudget.from_dict(_budget)

        _config = d.pop("config", UNSET)
        config: StartEvolutionRunRequestConfig | Unset
        if isinstance(_config, Unset):
            config = UNSET
        else:
            config = StartEvolutionRunRequestConfig.from_dict(_config)

        start_evolution_run_request = cls(
            scenario_id=scenario_id,
            effort=effort,
            objective=objective,
            budget=budget,
            config=config,
        )

        return start_evolution_run_request

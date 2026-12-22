from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.evolution_run_budget import EvolutionRunBudget
    from ..models.evolution_run_config import EvolutionRunConfig
    from ..models.evolution_run_progress import EvolutionRunProgress
    from ..models.evolution_run_spent import EvolutionRunSpent


T = TypeVar("T", bound="EvolutionRun")


@_attrs_define
class EvolutionRun:
    """molt's evolution run, as molt answers it, with the hosted session it was started from.

    Attributes:
        mode (str):
        id (str):
        scenario_id (str):
        benchmark (str): What every evaluation of the run is on, kept to the run's end: for a run started here, the id
            of the latest version of the scenario's benchmark when it started (a `version_id` of `listBenchmarks`); for one
            started on molt directly, what it was started with
        status (str): Whether the run goes on (pending, running, paused) or how it ended
        budget (EvolutionRunBudget): The run's two orthogonal limits: `max_proposals` (candidate harnesses admitted into
            outer `dev` validation; baseline Gen-0 certification and guardrail rejections cost 0) and `max_trials`
            (training-instance trials across the entire run; a harness and task the run already measured cost 0, and
            failed/infra_error trials are refunded).
        spent (EvolutionRunSpent): What the run has used across settled steps: outer-validated proposals, training
            trials, and customer credits debited for settled evaluations.
        progress (EvolutionRunProgress): Real-time intra-step progress of the evolution run written by molt while a step
            is under way.
        session_id (None | str): The hosted session it was started from (X-Session-Id); null when it was started from
            none, or on molt directly
        judge_model (None | str | Unset): The platform judge for this evolution, including training and candidate
            selection.
        objective (str | Unset):
        effort (None | str | Unset): The 3-tier effort preset the run was started with, or null when started without one
        config (EvolutionRunConfig | Unset): What the run was started with
        error (None | str | Unset):
        created_at (datetime.datetime | Unset):
        updated_at (datetime.datetime | Unset):
    """

    mode: str
    id: str
    scenario_id: str
    benchmark: str
    status: str
    budget: EvolutionRunBudget
    spent: EvolutionRunSpent
    progress: EvolutionRunProgress
    session_id: None | str
    judge_model: None | str | Unset = UNSET
    objective: str | Unset = UNSET
    effort: None | str | Unset = UNSET
    config: EvolutionRunConfig | Unset = UNSET
    error: None | str | Unset = UNSET
    created_at: datetime.datetime | Unset = UNSET
    updated_at: datetime.datetime | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        mode = self.mode

        id = self.id

        scenario_id = self.scenario_id

        benchmark = self.benchmark

        status = self.status

        budget = self.budget.to_dict()

        spent = self.spent.to_dict()

        progress = self.progress.to_dict()

        session_id: None | str
        session_id = self.session_id

        judge_model: None | str | Unset
        if isinstance(self.judge_model, Unset):
            judge_model = UNSET
        else:
            judge_model = self.judge_model

        objective = self.objective

        effort: None | str | Unset
        if isinstance(self.effort, Unset):
            effort = UNSET
        else:
            effort = self.effort

        config: dict[str, Any] | Unset = UNSET
        if not isinstance(self.config, Unset):
            config = self.config.to_dict()

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        created_at: str | Unset = UNSET
        if not isinstance(self.created_at, Unset):
            created_at = self.created_at.isoformat()

        updated_at: str | Unset = UNSET
        if not isinstance(self.updated_at, Unset):
            updated_at = self.updated_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "mode": mode,
                "id": id,
                "scenario_id": scenario_id,
                "benchmark": benchmark,
                "status": status,
                "budget": budget,
                "spent": spent,
                "progress": progress,
                "session_id": session_id,
            }
        )
        if judge_model is not UNSET:
            field_dict["judge_model"] = judge_model
        if objective is not UNSET:
            field_dict["objective"] = objective
        if effort is not UNSET:
            field_dict["effort"] = effort
        if config is not UNSET:
            field_dict["config"] = config
        if error is not UNSET:
            field_dict["error"] = error
        if created_at is not UNSET:
            field_dict["created_at"] = created_at
        if updated_at is not UNSET:
            field_dict["updated_at"] = updated_at

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.evolution_run_budget import EvolutionRunBudget
        from ..models.evolution_run_config import EvolutionRunConfig
        from ..models.evolution_run_progress import EvolutionRunProgress
        from ..models.evolution_run_spent import EvolutionRunSpent

        d = dict(src_dict)
        mode = d.pop("mode")

        id = d.pop("id")

        scenario_id = d.pop("scenario_id")

        benchmark = d.pop("benchmark")

        status = d.pop("status")

        budget = EvolutionRunBudget.from_dict(d.pop("budget"))

        spent = EvolutionRunSpent.from_dict(d.pop("spent"))

        progress = EvolutionRunProgress.from_dict(d.pop("progress"))

        def _parse_session_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        session_id = _parse_session_id(d.pop("session_id"))

        def _parse_judge_model(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        judge_model = _parse_judge_model(d.pop("judge_model", UNSET))

        objective = d.pop("objective", UNSET)

        def _parse_effort(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        effort = _parse_effort(d.pop("effort", UNSET))

        _config = d.pop("config", UNSET)
        config: EvolutionRunConfig | Unset
        if isinstance(_config, Unset):
            config = UNSET
        else:
            config = EvolutionRunConfig.from_dict(_config)

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        _created_at = d.pop("created_at", UNSET)
        created_at: datetime.datetime | Unset
        if isinstance(_created_at, Unset):
            created_at = UNSET
        else:
            created_at = datetime.datetime.fromisoformat(_created_at)

        _updated_at = d.pop("updated_at", UNSET)
        updated_at: datetime.datetime | Unset
        if isinstance(_updated_at, Unset):
            updated_at = UNSET
        else:
            updated_at = datetime.datetime.fromisoformat(_updated_at)

        evolution_run = cls(
            mode=mode,
            id=id,
            scenario_id=scenario_id,
            benchmark=benchmark,
            status=status,
            budget=budget,
            spent=spent,
            progress=progress,
            session_id=session_id,
            judge_model=judge_model,
            objective=objective,
            effort=effort,
            config=config,
            error=error,
            created_at=created_at,
            updated_at=updated_at,
        )

        evolution_run.additional_properties = d
        return evolution_run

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

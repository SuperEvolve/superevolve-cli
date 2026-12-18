from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.evolution_run_progress_best_train_objectives import (
        EvolutionRunProgressBestTrainObjectives,
    )
    from ..models.evolution_run_progress_champion_dev_objectives import (
        EvolutionRunProgressChampionDevObjectives,
    )
    from ..models.search_node import SearchNode


T = TypeVar("T", bound="EvolutionRunProgress")


@_attrs_define
class EvolutionRunProgress:
    """Real-time intra-step progress of the evolution run written by molt while a step is under way.

    Attributes:
        current_step (int): 1-indexed evolution step currently executing; 0 before the first starts
        proposals_done (int): Candidate harnesses admitted into outer validation so far (live intra-step count included)
        max_proposals (int): Maximum proposals allowed for this run (budget max_proposals)
        phase (str): queued, certifying_baseline, mutating, evaluating_train, certifying_dev, or how the run ended
        trials_done (int): Training-instance trials consumed across the run so far (live intra-step count included)
        max_trials (int): Maximum training-instance trials allowed for this run (budget max_trials)
        active_eval_run_ids (list[str]): The evaluation runs going on now
        best_train_score (float | None): Primary objective value of the best train evaluation so far; null before the
            first
        champion_dev_score (float | None): Primary objective value of the dev frontier snapshot the run compares its
            candidates with, one scored on the run's benchmark; null until one is
        message (str): molt's own one-line note of what it is doing
        updated_at (datetime.datetime):
        active_nodes (list[SearchNode] | Unset): Live search DAG nodes currently exploring on train or validating on dev
        best_train_objectives (EvolutionRunProgressBestTrainObjectives | Unset):
        champion_dev_objectives (EvolutionRunProgressChampionDevObjectives | Unset):
        pareto_frontier_size (int | Unset): Number of non-dominated verified snapshots on the Pareto frontier of the
            run's benchmark version: those scored on it, which the run compares its candidates with
    """

    current_step: int
    proposals_done: int
    max_proposals: int
    phase: str
    trials_done: int
    max_trials: int
    active_eval_run_ids: list[str]
    best_train_score: float | None
    champion_dev_score: float | None
    message: str
    updated_at: datetime.datetime
    active_nodes: list[SearchNode] | Unset = UNSET
    best_train_objectives: EvolutionRunProgressBestTrainObjectives | Unset = UNSET
    champion_dev_objectives: EvolutionRunProgressChampionDevObjectives | Unset = UNSET
    pareto_frontier_size: int | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        current_step = self.current_step

        proposals_done = self.proposals_done

        max_proposals = self.max_proposals

        phase = self.phase

        trials_done = self.trials_done

        max_trials = self.max_trials

        active_eval_run_ids = self.active_eval_run_ids

        best_train_score: float | None
        best_train_score = self.best_train_score

        champion_dev_score: float | None
        champion_dev_score = self.champion_dev_score

        message = self.message

        updated_at = self.updated_at.isoformat()

        active_nodes: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.active_nodes, Unset):
            active_nodes = []
            for active_nodes_item_data in self.active_nodes:
                active_nodes_item = active_nodes_item_data.to_dict()
                active_nodes.append(active_nodes_item)

        best_train_objectives: dict[str, Any] | Unset = UNSET
        if not isinstance(self.best_train_objectives, Unset):
            best_train_objectives = self.best_train_objectives.to_dict()

        champion_dev_objectives: dict[str, Any] | Unset = UNSET
        if not isinstance(self.champion_dev_objectives, Unset):
            champion_dev_objectives = self.champion_dev_objectives.to_dict()

        pareto_frontier_size = self.pareto_frontier_size

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "current_step": current_step,
                "proposals_done": proposals_done,
                "max_proposals": max_proposals,
                "phase": phase,
                "trials_done": trials_done,
                "max_trials": max_trials,
                "active_eval_run_ids": active_eval_run_ids,
                "best_train_score": best_train_score,
                "champion_dev_score": champion_dev_score,
                "message": message,
                "updated_at": updated_at,
            }
        )
        if active_nodes is not UNSET:
            field_dict["active_nodes"] = active_nodes
        if best_train_objectives is not UNSET:
            field_dict["best_train_objectives"] = best_train_objectives
        if champion_dev_objectives is not UNSET:
            field_dict["champion_dev_objectives"] = champion_dev_objectives
        if pareto_frontier_size is not UNSET:
            field_dict["pareto_frontier_size"] = pareto_frontier_size

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.evolution_run_progress_best_train_objectives import (
            EvolutionRunProgressBestTrainObjectives,
        )
        from ..models.evolution_run_progress_champion_dev_objectives import (
            EvolutionRunProgressChampionDevObjectives,
        )
        from ..models.search_node import SearchNode

        d = dict(src_dict)
        current_step = d.pop("current_step")

        proposals_done = d.pop("proposals_done")

        max_proposals = d.pop("max_proposals")

        phase = d.pop("phase")

        trials_done = d.pop("trials_done")

        max_trials = d.pop("max_trials")

        active_eval_run_ids = cast(list[str], d.pop("active_eval_run_ids"))

        def _parse_best_train_score(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        best_train_score = _parse_best_train_score(d.pop("best_train_score"))

        def _parse_champion_dev_score(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        champion_dev_score = _parse_champion_dev_score(d.pop("champion_dev_score"))

        message = d.pop("message")

        updated_at = datetime.datetime.fromisoformat(d.pop("updated_at"))

        _active_nodes = d.pop("active_nodes", UNSET)
        active_nodes: list[SearchNode] | Unset = UNSET
        if _active_nodes is not UNSET:
            active_nodes = []
            for active_nodes_item_data in _active_nodes:
                active_nodes_item = SearchNode.from_dict(active_nodes_item_data)

                active_nodes.append(active_nodes_item)

        _best_train_objectives = d.pop("best_train_objectives", UNSET)
        best_train_objectives: EvolutionRunProgressBestTrainObjectives | Unset
        if isinstance(_best_train_objectives, Unset):
            best_train_objectives = UNSET
        else:
            best_train_objectives = EvolutionRunProgressBestTrainObjectives.from_dict(
                _best_train_objectives
            )

        _champion_dev_objectives = d.pop("champion_dev_objectives", UNSET)
        champion_dev_objectives: EvolutionRunProgressChampionDevObjectives | Unset
        if isinstance(_champion_dev_objectives, Unset):
            champion_dev_objectives = UNSET
        else:
            champion_dev_objectives = (
                EvolutionRunProgressChampionDevObjectives.from_dict(
                    _champion_dev_objectives
                )
            )

        pareto_frontier_size = d.pop("pareto_frontier_size", UNSET)

        evolution_run_progress = cls(
            current_step=current_step,
            proposals_done=proposals_done,
            max_proposals=max_proposals,
            phase=phase,
            trials_done=trials_done,
            max_trials=max_trials,
            active_eval_run_ids=active_eval_run_ids,
            best_train_score=best_train_score,
            champion_dev_score=champion_dev_score,
            message=message,
            updated_at=updated_at,
            active_nodes=active_nodes,
            best_train_objectives=best_train_objectives,
            champion_dev_objectives=champion_dev_objectives,
            pareto_frontier_size=pareto_frontier_size,
        )

        evolution_run_progress.additional_properties = d
        return evolution_run_progress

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

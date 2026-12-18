from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.candidate import Candidate
    from ..models.scenario import Scenario
    from ..models.scenario_guidance import ScenarioGuidance
    from ..models.scenario_lineage_objective_specs_item import (
        ScenarioLineageObjectiveSpecsItem,
    )
    from ..models.search_node import SearchNode
    from ..models.snapshot import Snapshot


T = TypeVar("T", bound="ScenarioLineage")


@_attrs_define
class ScenarioLineage:
    """
    Attributes:
        head_snapshot_id (str):
        active_snapshot_id (str):
        snapshots (list[Snapshot]):
        candidates (list[Candidate]):
        scenario (Scenario | Unset): molt's scenario, as molt answers it.
        objectives (list[str] | Unset):
        objective_specs (list[ScenarioLineageObjectiveSpecsItem] | Unset):
        pareto_snapshot_ids (list[str] | Unset): IDs of non-dominated verified snapshots, each compared only with
            snapshots scored on its own benchmark: one multi-objective Pareto frontier per benchmark the scenario's runs
            were on
        search_nodes (list[SearchNode] | Unset): Unified persisted and live search DAG nodes (linear, tree, or multi-
            parent crossover DAG)
        guidances (list[ScenarioGuidance] | Unset): User steering directives submitted for this scenario
    """

    head_snapshot_id: str
    active_snapshot_id: str
    snapshots: list[Snapshot]
    candidates: list[Candidate]
    scenario: Scenario | Unset = UNSET
    objectives: list[str] | Unset = UNSET
    objective_specs: list[ScenarioLineageObjectiveSpecsItem] | Unset = UNSET
    pareto_snapshot_ids: list[str] | Unset = UNSET
    search_nodes: list[SearchNode] | Unset = UNSET
    guidances: list[ScenarioGuidance] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        head_snapshot_id = self.head_snapshot_id

        active_snapshot_id = self.active_snapshot_id

        snapshots = []
        for snapshots_item_data in self.snapshots:
            snapshots_item = snapshots_item_data.to_dict()
            snapshots.append(snapshots_item)

        candidates = []
        for candidates_item_data in self.candidates:
            candidates_item = candidates_item_data.to_dict()
            candidates.append(candidates_item)

        scenario: dict[str, Any] | Unset = UNSET
        if not isinstance(self.scenario, Unset):
            scenario = self.scenario.to_dict()

        objectives: list[str] | Unset = UNSET
        if not isinstance(self.objectives, Unset):
            objectives = self.objectives

        objective_specs: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.objective_specs, Unset):
            objective_specs = []
            for objective_specs_item_data in self.objective_specs:
                objective_specs_item = objective_specs_item_data.to_dict()
                objective_specs.append(objective_specs_item)

        pareto_snapshot_ids: list[str] | Unset = UNSET
        if not isinstance(self.pareto_snapshot_ids, Unset):
            pareto_snapshot_ids = self.pareto_snapshot_ids

        search_nodes: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.search_nodes, Unset):
            search_nodes = []
            for search_nodes_item_data in self.search_nodes:
                search_nodes_item = search_nodes_item_data.to_dict()
                search_nodes.append(search_nodes_item)

        guidances: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.guidances, Unset):
            guidances = []
            for guidances_item_data in self.guidances:
                guidances_item = guidances_item_data.to_dict()
                guidances.append(guidances_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "head_snapshot_id": head_snapshot_id,
                "active_snapshot_id": active_snapshot_id,
                "snapshots": snapshots,
                "candidates": candidates,
            }
        )
        if scenario is not UNSET:
            field_dict["scenario"] = scenario
        if objectives is not UNSET:
            field_dict["objectives"] = objectives
        if objective_specs is not UNSET:
            field_dict["objective_specs"] = objective_specs
        if pareto_snapshot_ids is not UNSET:
            field_dict["pareto_snapshot_ids"] = pareto_snapshot_ids
        if search_nodes is not UNSET:
            field_dict["search_nodes"] = search_nodes
        if guidances is not UNSET:
            field_dict["guidances"] = guidances

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.candidate import Candidate
        from ..models.scenario import Scenario
        from ..models.scenario_guidance import ScenarioGuidance
        from ..models.scenario_lineage_objective_specs_item import (
            ScenarioLineageObjectiveSpecsItem,
        )
        from ..models.search_node import SearchNode
        from ..models.snapshot import Snapshot

        d = dict(src_dict)
        head_snapshot_id = d.pop("head_snapshot_id")

        active_snapshot_id = d.pop("active_snapshot_id")

        snapshots = []
        _snapshots = d.pop("snapshots")
        for snapshots_item_data in _snapshots:
            snapshots_item = Snapshot.from_dict(snapshots_item_data)

            snapshots.append(snapshots_item)

        candidates = []
        _candidates = d.pop("candidates")
        for candidates_item_data in _candidates:
            candidates_item = Candidate.from_dict(candidates_item_data)

            candidates.append(candidates_item)

        _scenario = d.pop("scenario", UNSET)
        scenario: Scenario | Unset
        if isinstance(_scenario, Unset):
            scenario = UNSET
        else:
            scenario = Scenario.from_dict(_scenario)

        objectives = cast(list[str], d.pop("objectives", UNSET))

        _objective_specs = d.pop("objective_specs", UNSET)
        objective_specs: list[ScenarioLineageObjectiveSpecsItem] | Unset = UNSET
        if _objective_specs is not UNSET:
            objective_specs = []
            for objective_specs_item_data in _objective_specs:
                objective_specs_item = ScenarioLineageObjectiveSpecsItem.from_dict(
                    objective_specs_item_data
                )

                objective_specs.append(objective_specs_item)

        pareto_snapshot_ids = cast(list[str], d.pop("pareto_snapshot_ids", UNSET))

        _search_nodes = d.pop("search_nodes", UNSET)
        search_nodes: list[SearchNode] | Unset = UNSET
        if _search_nodes is not UNSET:
            search_nodes = []
            for search_nodes_item_data in _search_nodes:
                search_nodes_item = SearchNode.from_dict(search_nodes_item_data)

                search_nodes.append(search_nodes_item)

        _guidances = d.pop("guidances", UNSET)
        guidances: list[ScenarioGuidance] | Unset = UNSET
        if _guidances is not UNSET:
            guidances = []
            for guidances_item_data in _guidances:
                guidances_item = ScenarioGuidance.from_dict(guidances_item_data)

                guidances.append(guidances_item)

        scenario_lineage = cls(
            head_snapshot_id=head_snapshot_id,
            active_snapshot_id=active_snapshot_id,
            snapshots=snapshots,
            candidates=candidates,
            scenario=scenario,
            objectives=objectives,
            objective_specs=objective_specs,
            pareto_snapshot_ids=pareto_snapshot_ids,
            search_nodes=search_nodes,
            guidances=guidances,
        )

        scenario_lineage.additional_properties = d
        return scenario_lineage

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

from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.scenario_activation_rule import ScenarioActivationRule
    from ..models.scenario_adapter_spec_type_0 import ScenarioAdapterSpecType0
    from ..models.scenario_components_item import ScenarioComponentsItem
    from ..models.scenario_harness_type_0 import ScenarioHarnessType0
    from ..models.scenario_objective_specs_item import ScenarioObjectiveSpecsItem


T = TypeVar("T", bound="Scenario")


@_attrs_define
class Scenario:
    """molt's scenario, as molt answers it.

    Attributes:
        workspace_id (str):
        id (str):
        name (str):
        benchmark (str):
        agent (str):
        runtime (str):
        model (str):
        allowed_models (list[str]):
        head_snapshot_id (str): The latest verified snapshot
        active_snapshot_id (str): The snapshot in use
        activation_rule (ScenarioActivationRule):
        created_at (datetime.datetime):
        updated_at (datetime.datetime):
        judge_model (None | str | Unset): The platform model fixed for all managed grading in this scenario.
        harness (None | ScenarioHarnessType0 | Unset):
        adapter_spec (None | ScenarioAdapterSpecType0 | Unset):
        evaluator_provider (str | Unset):
        commit_number (int | Unset):
        objectives (list[str] | Unset):
        objective_specs (list[ScenarioObjectiveSpecsItem] | Unset):
        components (list[ScenarioComponentsItem] | Unset):
    """

    workspace_id: str
    id: str
    name: str
    benchmark: str
    agent: str
    runtime: str
    model: str
    allowed_models: list[str]
    head_snapshot_id: str
    active_snapshot_id: str
    activation_rule: ScenarioActivationRule
    created_at: datetime.datetime
    updated_at: datetime.datetime
    judge_model: None | str | Unset = UNSET
    harness: None | ScenarioHarnessType0 | Unset = UNSET
    adapter_spec: None | ScenarioAdapterSpecType0 | Unset = UNSET
    evaluator_provider: str | Unset = UNSET
    commit_number: int | Unset = UNSET
    objectives: list[str] | Unset = UNSET
    objective_specs: list[ScenarioObjectiveSpecsItem] | Unset = UNSET
    components: list[ScenarioComponentsItem] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.scenario_adapter_spec_type_0 import ScenarioAdapterSpecType0
        from ..models.scenario_harness_type_0 import ScenarioHarnessType0

        workspace_id = self.workspace_id

        id = self.id

        name = self.name

        benchmark = self.benchmark

        agent = self.agent

        runtime = self.runtime

        model = self.model

        allowed_models = self.allowed_models

        head_snapshot_id = self.head_snapshot_id

        active_snapshot_id = self.active_snapshot_id

        activation_rule = self.activation_rule.to_dict()

        created_at = self.created_at.isoformat()

        updated_at = self.updated_at.isoformat()

        judge_model: None | str | Unset
        if isinstance(self.judge_model, Unset):
            judge_model = UNSET
        else:
            judge_model = self.judge_model

        harness: dict[str, Any] | None | Unset
        if isinstance(self.harness, Unset):
            harness = UNSET
        elif isinstance(self.harness, ScenarioHarnessType0):
            harness = self.harness.to_dict()
        else:
            harness = self.harness

        adapter_spec: dict[str, Any] | None | Unset
        if isinstance(self.adapter_spec, Unset):
            adapter_spec = UNSET
        elif isinstance(self.adapter_spec, ScenarioAdapterSpecType0):
            adapter_spec = self.adapter_spec.to_dict()
        else:
            adapter_spec = self.adapter_spec

        evaluator_provider = self.evaluator_provider

        commit_number = self.commit_number

        objectives: list[str] | Unset = UNSET
        if not isinstance(self.objectives, Unset):
            objectives = self.objectives

        objective_specs: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.objective_specs, Unset):
            objective_specs = []
            for objective_specs_item_data in self.objective_specs:
                objective_specs_item = objective_specs_item_data.to_dict()
                objective_specs.append(objective_specs_item)

        components: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.components, Unset):
            components = []
            for components_item_data in self.components:
                components_item = components_item_data.to_dict()
                components.append(components_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "workspace_id": workspace_id,
                "id": id,
                "name": name,
                "benchmark": benchmark,
                "agent": agent,
                "runtime": runtime,
                "model": model,
                "allowed_models": allowed_models,
                "head_snapshot_id": head_snapshot_id,
                "active_snapshot_id": active_snapshot_id,
                "activation_rule": activation_rule,
                "created_at": created_at,
                "updated_at": updated_at,
            }
        )
        if judge_model is not UNSET:
            field_dict["judge_model"] = judge_model
        if harness is not UNSET:
            field_dict["harness"] = harness
        if adapter_spec is not UNSET:
            field_dict["adapter_spec"] = adapter_spec
        if evaluator_provider is not UNSET:
            field_dict["evaluator_provider"] = evaluator_provider
        if commit_number is not UNSET:
            field_dict["commit_number"] = commit_number
        if objectives is not UNSET:
            field_dict["objectives"] = objectives
        if objective_specs is not UNSET:
            field_dict["objective_specs"] = objective_specs
        if components is not UNSET:
            field_dict["components"] = components

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.scenario_activation_rule import ScenarioActivationRule
        from ..models.scenario_adapter_spec_type_0 import ScenarioAdapterSpecType0
        from ..models.scenario_components_item import ScenarioComponentsItem
        from ..models.scenario_harness_type_0 import ScenarioHarnessType0
        from ..models.scenario_objective_specs_item import ScenarioObjectiveSpecsItem

        d = dict(src_dict)
        workspace_id = d.pop("workspace_id")

        id = d.pop("id")

        name = d.pop("name")

        benchmark = d.pop("benchmark")

        agent = d.pop("agent")

        runtime = d.pop("runtime")

        model = d.pop("model")

        allowed_models = cast(list[str], d.pop("allowed_models"))

        head_snapshot_id = d.pop("head_snapshot_id")

        active_snapshot_id = d.pop("active_snapshot_id")

        activation_rule = ScenarioActivationRule.from_dict(d.pop("activation_rule"))

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        updated_at = datetime.datetime.fromisoformat(d.pop("updated_at"))

        def _parse_judge_model(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        judge_model = _parse_judge_model(d.pop("judge_model", UNSET))

        def _parse_harness(data: object) -> None | ScenarioHarnessType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                harness_type_0 = ScenarioHarnessType0.from_dict(data)

                return harness_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | ScenarioHarnessType0 | Unset, data)

        harness = _parse_harness(d.pop("harness", UNSET))

        def _parse_adapter_spec(
            data: object,
        ) -> None | ScenarioAdapterSpecType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                adapter_spec_type_0 = ScenarioAdapterSpecType0.from_dict(data)

                return adapter_spec_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | ScenarioAdapterSpecType0 | Unset, data)

        adapter_spec = _parse_adapter_spec(d.pop("adapter_spec", UNSET))

        evaluator_provider = d.pop("evaluator_provider", UNSET)

        commit_number = d.pop("commit_number", UNSET)

        objectives = cast(list[str], d.pop("objectives", UNSET))

        _objective_specs = d.pop("objective_specs", UNSET)
        objective_specs: list[ScenarioObjectiveSpecsItem] | Unset = UNSET
        if _objective_specs is not UNSET:
            objective_specs = []
            for objective_specs_item_data in _objective_specs:
                objective_specs_item = ScenarioObjectiveSpecsItem.from_dict(
                    objective_specs_item_data
                )

                objective_specs.append(objective_specs_item)

        _components = d.pop("components", UNSET)
        components: list[ScenarioComponentsItem] | Unset = UNSET
        if _components is not UNSET:
            components = []
            for components_item_data in _components:
                components_item = ScenarioComponentsItem.from_dict(components_item_data)

                components.append(components_item)

        scenario = cls(
            workspace_id=workspace_id,
            id=id,
            name=name,
            benchmark=benchmark,
            agent=agent,
            runtime=runtime,
            model=model,
            allowed_models=allowed_models,
            head_snapshot_id=head_snapshot_id,
            active_snapshot_id=active_snapshot_id,
            activation_rule=activation_rule,
            created_at=created_at,
            updated_at=updated_at,
            judge_model=judge_model,
            harness=harness,
            adapter_spec=adapter_spec,
            evaluator_provider=evaluator_provider,
            commit_number=commit_number,
            objectives=objectives,
            objective_specs=objective_specs,
            components=components,
        )

        scenario.additional_properties = d
        return scenario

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

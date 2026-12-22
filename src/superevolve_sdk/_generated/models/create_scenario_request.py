from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define

from ..models.create_scenario_request_agent import CreateScenarioRequestAgent
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.adapter_spec import AdapterSpec
    from ..models.create_scenario_request_activation_rule import (
        CreateScenarioRequestActivationRule,
    )
    from ..models.create_scenario_request_seed_files import (
        CreateScenarioRequestSeedFiles,
    )


T = TypeVar("T", bound="CreateScenarioRequest")


@_attrs_define
class CreateScenarioRequest:
    """
    Attributes:
        name (str):
        benchmark (str): The SuperEval benchmark the scenario evolves on
        model (str):
        activation_rule (CreateScenarioRequestActivationRule):
        judge_model (str | Unset): A priced provider/model id from GET /v1/models. Omit to freeze the current platform
            default.
        agent (CreateScenarioRequestAgent | Unset): The driver the harness runs on. Omit it to take the harness's own:
            the one a named Harness revision was saved for, custom with an adapter_spec, else the one its files mark
            (`agent_required` when none does).
        runtime (str | Unset): Omit for the driver's default runtime on the account's gateway
        allowed_models (list[str] | Unset): Priced gateway model ids, including model. Omit for a fixed model.
        adapter_spec (AdapterSpec | Unset):
        harness (str | Unset): A named Harness revision in this workspace. Supply exactly one of harness or seed_files.
        seed_files (CreateScenarioRequestSeedFiles | Unset): The agent's first files, relative path to content
        objectives (list[str] | Unset): Built-in metrics, numeric reward keys or metrics.<key> aggregate outputs,
            primary first
    """

    name: str
    benchmark: str
    model: str
    activation_rule: CreateScenarioRequestActivationRule
    judge_model: str | Unset = UNSET
    agent: CreateScenarioRequestAgent | Unset = UNSET
    runtime: str | Unset = UNSET
    allowed_models: list[str] | Unset = UNSET
    adapter_spec: AdapterSpec | Unset = UNSET
    harness: str | Unset = UNSET
    seed_files: CreateScenarioRequestSeedFiles | Unset = UNSET
    objectives: list[str] | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        benchmark = self.benchmark

        model = self.model

        activation_rule = self.activation_rule.to_dict()

        judge_model = self.judge_model

        agent: str | Unset = UNSET
        if not isinstance(self.agent, Unset):
            agent = self.agent.value

        runtime = self.runtime

        allowed_models: list[str] | Unset = UNSET
        if not isinstance(self.allowed_models, Unset):
            allowed_models = self.allowed_models

        adapter_spec: dict[str, Any] | Unset = UNSET
        if not isinstance(self.adapter_spec, Unset):
            adapter_spec = self.adapter_spec.to_dict()

        harness = self.harness

        seed_files: dict[str, Any] | Unset = UNSET
        if not isinstance(self.seed_files, Unset):
            seed_files = self.seed_files.to_dict()

        objectives: list[str] | Unset = UNSET
        if not isinstance(self.objectives, Unset):
            objectives = self.objectives

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
                "benchmark": benchmark,
                "model": model,
                "activation_rule": activation_rule,
            }
        )
        if judge_model is not UNSET:
            field_dict["judge_model"] = judge_model
        if agent is not UNSET:
            field_dict["agent"] = agent
        if runtime is not UNSET:
            field_dict["runtime"] = runtime
        if allowed_models is not UNSET:
            field_dict["allowed_models"] = allowed_models
        if adapter_spec is not UNSET:
            field_dict["adapter_spec"] = adapter_spec
        if harness is not UNSET:
            field_dict["harness"] = harness
        if seed_files is not UNSET:
            field_dict["seed_files"] = seed_files
        if objectives is not UNSET:
            field_dict["objectives"] = objectives

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.adapter_spec import AdapterSpec
        from ..models.create_scenario_request_activation_rule import (
            CreateScenarioRequestActivationRule,
        )
        from ..models.create_scenario_request_seed_files import (
            CreateScenarioRequestSeedFiles,
        )

        d = dict(src_dict)
        name = d.pop("name")

        benchmark = d.pop("benchmark")

        model = d.pop("model")

        activation_rule = CreateScenarioRequestActivationRule.from_dict(
            d.pop("activation_rule")
        )

        judge_model = d.pop("judge_model", UNSET)

        _agent = d.pop("agent", UNSET)
        agent: CreateScenarioRequestAgent | Unset
        if isinstance(_agent, Unset):
            agent = UNSET
        else:
            agent = CreateScenarioRequestAgent(_agent)

        runtime = d.pop("runtime", UNSET)

        allowed_models = cast(list[str], d.pop("allowed_models", UNSET))

        _adapter_spec = d.pop("adapter_spec", UNSET)
        adapter_spec: AdapterSpec | Unset
        if isinstance(_adapter_spec, Unset):
            adapter_spec = UNSET
        else:
            adapter_spec = AdapterSpec.from_dict(_adapter_spec)

        harness = d.pop("harness", UNSET)

        _seed_files = d.pop("seed_files", UNSET)
        seed_files: CreateScenarioRequestSeedFiles | Unset
        if isinstance(_seed_files, Unset):
            seed_files = UNSET
        else:
            seed_files = CreateScenarioRequestSeedFiles.from_dict(_seed_files)

        objectives = cast(list[str], d.pop("objectives", UNSET))

        create_scenario_request = cls(
            name=name,
            benchmark=benchmark,
            model=model,
            activation_rule=activation_rule,
            judge_model=judge_model,
            agent=agent,
            runtime=runtime,
            allowed_models=allowed_models,
            adapter_spec=adapter_spec,
            harness=harness,
            seed_files=seed_files,
            objectives=objectives,
        )

        return create_scenario_request

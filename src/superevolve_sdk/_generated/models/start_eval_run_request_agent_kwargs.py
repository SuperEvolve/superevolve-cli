from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.adapter_spec import AdapterSpec
    from ..models.start_eval_run_request_agent_kwargs_trial_tool import (
        StartEvalRunRequestAgentKwargsTrialTool,
    )


T = TypeVar("T", bound="StartEvalRunRequestAgentKwargs")


@_attrs_define
class StartEvalRunRequestAgentKwargs:
    """
    Attributes:
        adapter_spec (AdapterSpec | Unset):
        trial_tool (StartEvalRunRequestAgentKwargsTrialTool | Unset): Explicitly authorize one workspace tool on an
            independent train agent run. Each logical trial can make one call, including its retries. The live grant must
            also cover the price. Omit for offline evaluation.
        deadline_sec (int | Unset): Seconds the driver may run on a task before it is stopped (1500 when absent).
    """

    adapter_spec: AdapterSpec | Unset = UNSET
    trial_tool: StartEvalRunRequestAgentKwargsTrialTool | Unset = UNSET
    deadline_sec: int | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        adapter_spec: dict[str, Any] | Unset = UNSET
        if not isinstance(self.adapter_spec, Unset):
            adapter_spec = self.adapter_spec.to_dict()

        trial_tool: dict[str, Any] | Unset = UNSET
        if not isinstance(self.trial_tool, Unset):
            trial_tool = self.trial_tool.to_dict()

        deadline_sec = self.deadline_sec

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if adapter_spec is not UNSET:
            field_dict["adapter_spec"] = adapter_spec
        if trial_tool is not UNSET:
            field_dict["trial_tool"] = trial_tool
        if deadline_sec is not UNSET:
            field_dict["deadline_sec"] = deadline_sec

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.adapter_spec import AdapterSpec
        from ..models.start_eval_run_request_agent_kwargs_trial_tool import (
            StartEvalRunRequestAgentKwargsTrialTool,
        )

        d = dict(src_dict)
        _adapter_spec = d.pop("adapter_spec", UNSET)
        adapter_spec: AdapterSpec | Unset
        if isinstance(_adapter_spec, Unset):
            adapter_spec = UNSET
        else:
            adapter_spec = AdapterSpec.from_dict(_adapter_spec)

        _trial_tool = d.pop("trial_tool", UNSET)
        trial_tool: StartEvalRunRequestAgentKwargsTrialTool | Unset
        if isinstance(_trial_tool, Unset):
            trial_tool = UNSET
        else:
            trial_tool = StartEvalRunRequestAgentKwargsTrialTool.from_dict(_trial_tool)

        deadline_sec = d.pop("deadline_sec", UNSET)

        start_eval_run_request_agent_kwargs = cls(
            adapter_spec=adapter_spec,
            trial_tool=trial_tool,
            deadline_sec=deadline_sec,
        )

        return start_eval_run_request_agent_kwargs

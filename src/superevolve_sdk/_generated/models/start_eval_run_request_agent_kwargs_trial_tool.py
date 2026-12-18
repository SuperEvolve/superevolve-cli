from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

T = TypeVar("T", bound="StartEvalRunRequestAgentKwargsTrialTool")


@_attrs_define
class StartEvalRunRequestAgentKwargsTrialTool:
    """Explicitly authorize one workspace tool on an independent train agent run. Each logical trial can make one call,
    including its retries. The live grant must also cover the price. Omit for offline evaluation.

        Attributes:
            name (str):
            max_charge_micro_credits (int):
    """

    name: str
    max_charge_micro_credits: int

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        max_charge_micro_credits = self.max_charge_micro_credits

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
                "max_charge_micro_credits": max_charge_micro_credits,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name")

        max_charge_micro_credits = d.pop("max_charge_micro_credits")

        start_eval_run_request_agent_kwargs_trial_tool = cls(
            name=name,
            max_charge_micro_credits=max_charge_micro_credits,
        )

        return start_eval_run_request_agent_kwargs_trial_tool

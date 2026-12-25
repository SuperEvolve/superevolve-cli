from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="EvalTrialUsage")


@_attrs_define
class EvalTrialUsage:
    """
    Attributes:
        agent_model_credits (float | None | Unset): This trial's model credits for answering. Null without a matching
            receipt.
        verifier_model_credits (float | None | Unset): This trial's model credits for grading. Null without a matching
            receipt.
        tool_credits (float | None | Unset): This trial's credits for the tools its agent called. Null without a charged
            call.
        charged_credits (float | None | Unset): Customer credits charged for this trial's model and tool calls at
            settlement, less what was given back when the trial failed for the platform's reason; null without receipts.
            Sandbox charges belong to the whole run.
    """

    agent_model_credits: float | None | Unset = UNSET
    verifier_model_credits: float | None | Unset = UNSET
    tool_credits: float | None | Unset = UNSET
    charged_credits: float | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        agent_model_credits: float | None | Unset
        if isinstance(self.agent_model_credits, Unset):
            agent_model_credits = UNSET
        else:
            agent_model_credits = self.agent_model_credits

        verifier_model_credits: float | None | Unset
        if isinstance(self.verifier_model_credits, Unset):
            verifier_model_credits = UNSET
        else:
            verifier_model_credits = self.verifier_model_credits

        tool_credits: float | None | Unset
        if isinstance(self.tool_credits, Unset):
            tool_credits = UNSET
        else:
            tool_credits = self.tool_credits

        charged_credits: float | None | Unset
        if isinstance(self.charged_credits, Unset):
            charged_credits = UNSET
        else:
            charged_credits = self.charged_credits

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if agent_model_credits is not UNSET:
            field_dict["agent_model_credits"] = agent_model_credits
        if verifier_model_credits is not UNSET:
            field_dict["verifier_model_credits"] = verifier_model_credits
        if tool_credits is not UNSET:
            field_dict["tool_credits"] = tool_credits
        if charged_credits is not UNSET:
            field_dict["charged_credits"] = charged_credits

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)

        def _parse_agent_model_credits(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        agent_model_credits = _parse_agent_model_credits(
            d.pop("agent_model_credits", UNSET)
        )

        def _parse_verifier_model_credits(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        verifier_model_credits = _parse_verifier_model_credits(
            d.pop("verifier_model_credits", UNSET)
        )

        def _parse_tool_credits(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        tool_credits = _parse_tool_credits(d.pop("tool_credits", UNSET))

        def _parse_charged_credits(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        charged_credits = _parse_charged_credits(d.pop("charged_credits", UNSET))

        eval_trial_usage = cls(
            agent_model_credits=agent_model_credits,
            verifier_model_credits=verifier_model_credits,
            tool_credits=tool_credits,
            charged_credits=charged_credits,
        )

        eval_trial_usage.additional_properties = d
        return eval_trial_usage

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

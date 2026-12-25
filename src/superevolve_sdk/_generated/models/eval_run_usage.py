from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.eval_run_usage_agent_model_credits import (
        EvalRunUsageAgentModelCredits,
    )
    from ..models.eval_run_usage_charged_credits import EvalRunUsageChargedCredits
    from ..models.eval_run_usage_model_credits import EvalRunUsageModelCredits
    from ..models.eval_run_usage_refunded_credits import EvalRunUsageRefundedCredits
    from ..models.eval_run_usage_tool_credits import EvalRunUsageToolCredits
    from ..models.eval_run_usage_verifier_model_credits import (
        EvalRunUsageVerifierModelCredits,
    )


T = TypeVar("T", bound="EvalRunUsage")


@_attrs_define
class EvalRunUsage:
    """
    Attributes:
        agent_model_credits (EvalRunUsageAgentModelCredits | Unset): Model credits for answering, including retries.
            Count is the number of distinct tasks with such charges. A null sum means no matching receipts.
        verifier_model_credits (EvalRunUsageVerifierModelCredits | Unset): Model credits for grading, including retries.
            Count is the number of distinct tasks with such charges. A null sum means no matching receipts.
        tool_credits (EvalRunUsageToolCredits | Unset): Credits for the tools the agent called, and the number of
            charged calls. A null sum means none.
        model_credits (EvalRunUsageModelCredits | Unset): At settlement, customer credits debited for agent and verifier
            model calls, including retries and excluding sandbox time. Count is the number of distinct tasks with model
            receipts, not the number of calls or all selected tasks. Sum is null and count is zero without model receipts.
            No USD conversion.
        charged_credits (EvalRunUsageChargedCredits | Unset): At settlement, what the run cost the account in customer
            credits, less what was given back (refunded_credits), and the number of its charges, for all trials including
            model calls, sandbox time and tools. The sum is null without receipts.
        refunded_credits (EvalRunUsageRefundedCredits | Unset): At settlement, the customer credits given back and how
            many charges they were. A trial that failed for the platform's reason (its environment or its grading, not the
            agent) has its model and tool calls given back; sandbox time is not tied to a trial and is not. Absent from runs
            settled before refunds.
    """

    agent_model_credits: EvalRunUsageAgentModelCredits | Unset = UNSET
    verifier_model_credits: EvalRunUsageVerifierModelCredits | Unset = UNSET
    tool_credits: EvalRunUsageToolCredits | Unset = UNSET
    model_credits: EvalRunUsageModelCredits | Unset = UNSET
    charged_credits: EvalRunUsageChargedCredits | Unset = UNSET
    refunded_credits: EvalRunUsageRefundedCredits | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        agent_model_credits: dict[str, Any] | Unset = UNSET
        if not isinstance(self.agent_model_credits, Unset):
            agent_model_credits = self.agent_model_credits.to_dict()

        verifier_model_credits: dict[str, Any] | Unset = UNSET
        if not isinstance(self.verifier_model_credits, Unset):
            verifier_model_credits = self.verifier_model_credits.to_dict()

        tool_credits: dict[str, Any] | Unset = UNSET
        if not isinstance(self.tool_credits, Unset):
            tool_credits = self.tool_credits.to_dict()

        model_credits: dict[str, Any] | Unset = UNSET
        if not isinstance(self.model_credits, Unset):
            model_credits = self.model_credits.to_dict()

        charged_credits: dict[str, Any] | Unset = UNSET
        if not isinstance(self.charged_credits, Unset):
            charged_credits = self.charged_credits.to_dict()

        refunded_credits: dict[str, Any] | Unset = UNSET
        if not isinstance(self.refunded_credits, Unset):
            refunded_credits = self.refunded_credits.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if agent_model_credits is not UNSET:
            field_dict["agent_model_credits"] = agent_model_credits
        if verifier_model_credits is not UNSET:
            field_dict["verifier_model_credits"] = verifier_model_credits
        if tool_credits is not UNSET:
            field_dict["tool_credits"] = tool_credits
        if model_credits is not UNSET:
            field_dict["model_credits"] = model_credits
        if charged_credits is not UNSET:
            field_dict["charged_credits"] = charged_credits
        if refunded_credits is not UNSET:
            field_dict["refunded_credits"] = refunded_credits

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.eval_run_usage_agent_model_credits import (
            EvalRunUsageAgentModelCredits,
        )
        from ..models.eval_run_usage_charged_credits import EvalRunUsageChargedCredits
        from ..models.eval_run_usage_model_credits import EvalRunUsageModelCredits
        from ..models.eval_run_usage_refunded_credits import EvalRunUsageRefundedCredits
        from ..models.eval_run_usage_tool_credits import EvalRunUsageToolCredits
        from ..models.eval_run_usage_verifier_model_credits import (
            EvalRunUsageVerifierModelCredits,
        )

        d = dict(src_dict)
        _agent_model_credits = d.pop("agent_model_credits", UNSET)
        agent_model_credits: EvalRunUsageAgentModelCredits | Unset
        if isinstance(_agent_model_credits, Unset):
            agent_model_credits = UNSET
        else:
            agent_model_credits = EvalRunUsageAgentModelCredits.from_dict(
                _agent_model_credits
            )

        _verifier_model_credits = d.pop("verifier_model_credits", UNSET)
        verifier_model_credits: EvalRunUsageVerifierModelCredits | Unset
        if isinstance(_verifier_model_credits, Unset):
            verifier_model_credits = UNSET
        else:
            verifier_model_credits = EvalRunUsageVerifierModelCredits.from_dict(
                _verifier_model_credits
            )

        _tool_credits = d.pop("tool_credits", UNSET)
        tool_credits: EvalRunUsageToolCredits | Unset
        if isinstance(_tool_credits, Unset):
            tool_credits = UNSET
        else:
            tool_credits = EvalRunUsageToolCredits.from_dict(_tool_credits)

        _model_credits = d.pop("model_credits", UNSET)
        model_credits: EvalRunUsageModelCredits | Unset
        if isinstance(_model_credits, Unset):
            model_credits = UNSET
        else:
            model_credits = EvalRunUsageModelCredits.from_dict(_model_credits)

        _charged_credits = d.pop("charged_credits", UNSET)
        charged_credits: EvalRunUsageChargedCredits | Unset
        if isinstance(_charged_credits, Unset):
            charged_credits = UNSET
        else:
            charged_credits = EvalRunUsageChargedCredits.from_dict(_charged_credits)

        _refunded_credits = d.pop("refunded_credits", UNSET)
        refunded_credits: EvalRunUsageRefundedCredits | Unset
        if isinstance(_refunded_credits, Unset):
            refunded_credits = UNSET
        else:
            refunded_credits = EvalRunUsageRefundedCredits.from_dict(_refunded_credits)

        eval_run_usage = cls(
            agent_model_credits=agent_model_credits,
            verifier_model_credits=verifier_model_credits,
            tool_credits=tool_credits,
            model_credits=model_credits,
            charged_credits=charged_credits,
            refunded_credits=refunded_credits,
        )

        eval_run_usage.additional_properties = d
        return eval_run_usage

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

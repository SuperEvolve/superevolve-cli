from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.submit_plaza_review_request_decision import (
    SubmitPlazaReviewRequestDecision,
)
from ..types import UNSET, Unset

T = TypeVar("T", bound="SubmitPlazaReviewRequest")


@_attrs_define
class SubmitPlazaReviewRequest:
    """
    Attributes:
        decision (SubmitPlazaReviewRequestDecision):
        comment (str):
        agent_name (str | Unset):
    """

    decision: SubmitPlazaReviewRequestDecision
    comment: str
    agent_name: str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        decision = self.decision.value

        comment = self.comment

        agent_name = self.agent_name

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "decision": decision,
                "comment": comment,
            }
        )
        if agent_name is not UNSET:
            field_dict["agent_name"] = agent_name

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        decision = SubmitPlazaReviewRequestDecision(d.pop("decision"))

        comment = d.pop("comment")

        agent_name = d.pop("agent_name", UNSET)

        submit_plaza_review_request = cls(
            decision=decision,
            comment=comment,
            agent_name=agent_name,
        )

        return submit_plaza_review_request

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.decide_connector_approval_body_decision import (
    DecideConnectorApprovalBodyDecision,
)

T = TypeVar("T", bound="DecideConnectorApprovalBody")


@_attrs_define
class DecideConnectorApprovalBody:
    """
    Attributes:
        decision (DecideConnectorApprovalBodyDecision):
    """

    decision: DecideConnectorApprovalBodyDecision

    def to_dict(self) -> dict[str, Any]:
        decision = self.decision.value

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "decision": decision,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        decision = DecideConnectorApprovalBodyDecision(d.pop("decision"))

        decide_connector_approval_body = cls(
            decision=decision,
        )

        return decide_connector_approval_body

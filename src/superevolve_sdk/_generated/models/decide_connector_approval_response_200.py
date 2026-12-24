from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.connector_approval import ConnectorApproval


T = TypeVar("T", bound="DecideConnectorApprovalResponse200")


@_attrs_define
class DecideConnectorApprovalResponse200:
    """
    Attributes:
        approval (ConnectorApproval):
        waiting (list[str]):
    """

    approval: ConnectorApproval
    waiting: list[str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        approval = self.approval.to_dict()

        waiting = self.waiting

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "approval": approval,
                "waiting": waiting,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.connector_approval import ConnectorApproval

        d = dict(src_dict)
        approval = ConnectorApproval.from_dict(d.pop("approval"))

        waiting = cast(list[str], d.pop("waiting"))

        decide_connector_approval_response_200 = cls(
            approval=approval,
            waiting=waiting,
        )

        decide_connector_approval_response_200.additional_properties = d
        return decide_connector_approval_response_200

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

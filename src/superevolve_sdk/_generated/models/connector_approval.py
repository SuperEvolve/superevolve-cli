from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.connector_approval_arguments_type_0 import (
        ConnectorApprovalArgumentsType0,
    )


T = TypeVar("T", bound="ConnectorApproval")


@_attrs_define
class ConnectorApproval:
    """
    Attributes:
        approval_id (str):
        connector (str):
        tool (str):
        title (str): The service's own name for the tool
        arguments (ConnectorApprovalArgumentsType0 | None): What the call sends; null once it ran, was rejected or was
            withdrawn
        state (str):
        kind (str | Unset):
        event_id (str | Unset): Stable operation id followed by a colon and increasing state number
        turn (int | None | Unset):
        outcome (None | str | Unset): Only succeeded confirms success. Unknown includes legacy claims without a receipt.
        receipt (None | str | Unset): Receipt reference for a confirmed result, never the tool output
    """

    approval_id: str
    connector: str
    tool: str
    title: str
    arguments: ConnectorApprovalArgumentsType0 | None
    state: str
    kind: str | Unset = UNSET
    event_id: str | Unset = UNSET
    turn: int | None | Unset = UNSET
    outcome: None | str | Unset = UNSET
    receipt: None | str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.connector_approval_arguments_type_0 import (
            ConnectorApprovalArgumentsType0,
        )

        approval_id = self.approval_id

        connector = self.connector

        tool = self.tool

        title = self.title

        arguments: dict[str, Any] | None
        if isinstance(self.arguments, ConnectorApprovalArgumentsType0):
            arguments = self.arguments.to_dict()
        else:
            arguments = self.arguments

        state = self.state

        kind = self.kind

        event_id = self.event_id

        turn: int | None | Unset
        if isinstance(self.turn, Unset):
            turn = UNSET
        else:
            turn = self.turn

        outcome: None | str | Unset
        if isinstance(self.outcome, Unset):
            outcome = UNSET
        else:
            outcome = self.outcome

        receipt: None | str | Unset
        if isinstance(self.receipt, Unset):
            receipt = UNSET
        else:
            receipt = self.receipt

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "approval_id": approval_id,
                "connector": connector,
                "tool": tool,
                "title": title,
                "arguments": arguments,
                "state": state,
            }
        )
        if kind is not UNSET:
            field_dict["kind"] = kind
        if event_id is not UNSET:
            field_dict["event_id"] = event_id
        if turn is not UNSET:
            field_dict["turn"] = turn
        if outcome is not UNSET:
            field_dict["outcome"] = outcome
        if receipt is not UNSET:
            field_dict["receipt"] = receipt

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.connector_approval_arguments_type_0 import (
            ConnectorApprovalArgumentsType0,
        )

        d = dict(src_dict)
        approval_id = d.pop("approval_id")

        connector = d.pop("connector")

        tool = d.pop("tool")

        title = d.pop("title")

        def _parse_arguments(data: object) -> ConnectorApprovalArgumentsType0 | None:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                arguments_type_0 = ConnectorApprovalArgumentsType0.from_dict(data)

                return arguments_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(ConnectorApprovalArgumentsType0 | None, data)

        arguments = _parse_arguments(d.pop("arguments"))

        state = d.pop("state")

        kind = d.pop("kind", UNSET)

        event_id = d.pop("event_id", UNSET)

        def _parse_turn(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        turn = _parse_turn(d.pop("turn", UNSET))

        def _parse_outcome(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        outcome = _parse_outcome(d.pop("outcome", UNSET))

        def _parse_receipt(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        receipt = _parse_receipt(d.pop("receipt", UNSET))

        connector_approval = cls(
            approval_id=approval_id,
            connector=connector,
            tool=tool,
            title=title,
            arguments=arguments,
            state=state,
            kind=kind,
            event_id=event_id,
            turn=turn,
            outcome=outcome,
            receipt=receipt,
        )

        connector_approval.additional_properties = d
        return connector_approval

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

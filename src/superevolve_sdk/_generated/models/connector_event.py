from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="ConnectorEvent")


@_attrs_define
class ConnectorEvent:
    """
    Attributes:
        kind (str):
        event_id (str): Stable operation id followed by a colon and increasing state number
        turn (int | None):
        outcome (None | str): Only succeeded confirms success. Unknown includes legacy claims without a receipt.
        receipt (None | str): Receipt reference for a confirmed result, never the tool output
        approval_id (str):
        connector (str):
        tool (str):
        title (str):
        state (str):
    """

    kind: str
    event_id: str
    turn: int | None
    outcome: None | str
    receipt: None | str
    approval_id: str
    connector: str
    tool: str
    title: str
    state: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        kind = self.kind

        event_id = self.event_id

        turn: int | None
        turn = self.turn

        outcome: None | str
        outcome = self.outcome

        receipt: None | str
        receipt = self.receipt

        approval_id = self.approval_id

        connector = self.connector

        tool = self.tool

        title = self.title

        state = self.state

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "kind": kind,
                "event_id": event_id,
                "turn": turn,
                "outcome": outcome,
                "receipt": receipt,
                "approval_id": approval_id,
                "connector": connector,
                "tool": tool,
                "title": title,
                "state": state,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        kind = d.pop("kind")

        event_id = d.pop("event_id")

        def _parse_turn(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        turn = _parse_turn(d.pop("turn"))

        def _parse_outcome(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        outcome = _parse_outcome(d.pop("outcome"))

        def _parse_receipt(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        receipt = _parse_receipt(d.pop("receipt"))

        approval_id = d.pop("approval_id")

        connector = d.pop("connector")

        tool = d.pop("tool")

        title = d.pop("title")

        state = d.pop("state")

        connector_event = cls(
            kind=kind,
            event_id=event_id,
            turn=turn,
            outcome=outcome,
            receipt=receipt,
            approval_id=approval_id,
            connector=connector,
            tool=tool,
            title=title,
            state=state,
        )

        connector_event.additional_properties = d
        return connector_event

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

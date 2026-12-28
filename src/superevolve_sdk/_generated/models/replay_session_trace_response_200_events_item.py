from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.replay_session_trace_response_200_events_item_event import (
        ReplaySessionTraceResponse200EventsItemEvent,
    )


T = TypeVar("T", bound="ReplaySessionTraceResponse200EventsItem")


@_attrs_define
class ReplaySessionTraceResponse200EventsItem:
    """
    Attributes:
        seq (int):
        event (ReplaySessionTraceResponse200EventsItemEvent):
    """

    seq: int
    event: ReplaySessionTraceResponse200EventsItemEvent
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        seq = self.seq

        event = self.event.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "seq": seq,
                "event": event,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.replay_session_trace_response_200_events_item_event import (
            ReplaySessionTraceResponse200EventsItemEvent,
        )

        d = dict(src_dict)
        seq = d.pop("seq")

        event = ReplaySessionTraceResponse200EventsItemEvent.from_dict(d.pop("event"))

        replay_session_trace_response_200_events_item = cls(
            seq=seq,
            event=event,
        )

        replay_session_trace_response_200_events_item.additional_properties = d
        return replay_session_trace_response_200_events_item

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

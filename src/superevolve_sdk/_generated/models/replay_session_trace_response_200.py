from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.replay_session_trace_response_200_charges_item import (
        ReplaySessionTraceResponse200ChargesItem,
    )
    from ..models.replay_session_trace_response_200_events_item import (
        ReplaySessionTraceResponse200EventsItem,
    )
    from ..models.replay_session_trace_response_200_files_item import (
        ReplaySessionTraceResponse200FilesItem,
    )
    from ..models.replay_session_trace_response_200_tools_item import (
        ReplaySessionTraceResponse200ToolsItem,
    )
    from ..models.session_turn import SessionTurn


T = TypeVar("T", bound="ReplaySessionTraceResponse200")


@_attrs_define
class ReplaySessionTraceResponse200:
    """
    Attributes:
        session_id (str):
        through (int):
        next_after (int | None):
        events (list[ReplaySessionTraceResponse200EventsItem]):
        turns (list[SessionTurn] | Unset):
        files (list[ReplaySessionTraceResponse200FilesItem] | Unset):
        charges (list[ReplaySessionTraceResponse200ChargesItem] | Unset):
        tools (list[ReplaySessionTraceResponse200ToolsItem] | Unset):
    """

    session_id: str
    through: int
    next_after: int | None
    events: list[ReplaySessionTraceResponse200EventsItem]
    turns: list[SessionTurn] | Unset = UNSET
    files: list[ReplaySessionTraceResponse200FilesItem] | Unset = UNSET
    charges: list[ReplaySessionTraceResponse200ChargesItem] | Unset = UNSET
    tools: list[ReplaySessionTraceResponse200ToolsItem] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        session_id = self.session_id

        through = self.through

        next_after: int | None
        next_after = self.next_after

        events = []
        for events_item_data in self.events:
            events_item = events_item_data.to_dict()
            events.append(events_item)

        turns: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.turns, Unset):
            turns = []
            for turns_item_data in self.turns:
                turns_item = turns_item_data.to_dict()
                turns.append(turns_item)

        files: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.files, Unset):
            files = []
            for files_item_data in self.files:
                files_item = files_item_data.to_dict()
                files.append(files_item)

        charges: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.charges, Unset):
            charges = []
            for charges_item_data in self.charges:
                charges_item = charges_item_data.to_dict()
                charges.append(charges_item)

        tools: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.tools, Unset):
            tools = []
            for tools_item_data in self.tools:
                tools_item = tools_item_data.to_dict()
                tools.append(tools_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "session_id": session_id,
                "through": through,
                "next_after": next_after,
                "events": events,
            }
        )
        if turns is not UNSET:
            field_dict["turns"] = turns
        if files is not UNSET:
            field_dict["files"] = files
        if charges is not UNSET:
            field_dict["charges"] = charges
        if tools is not UNSET:
            field_dict["tools"] = tools

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.replay_session_trace_response_200_charges_item import (
            ReplaySessionTraceResponse200ChargesItem,
        )
        from ..models.replay_session_trace_response_200_events_item import (
            ReplaySessionTraceResponse200EventsItem,
        )
        from ..models.replay_session_trace_response_200_files_item import (
            ReplaySessionTraceResponse200FilesItem,
        )
        from ..models.replay_session_trace_response_200_tools_item import (
            ReplaySessionTraceResponse200ToolsItem,
        )
        from ..models.session_turn import SessionTurn

        d = dict(src_dict)
        session_id = d.pop("session_id")

        through = d.pop("through")

        def _parse_next_after(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        next_after = _parse_next_after(d.pop("next_after"))

        events = []
        _events = d.pop("events")
        for events_item_data in _events:
            events_item = ReplaySessionTraceResponse200EventsItem.from_dict(
                events_item_data
            )

            events.append(events_item)

        _turns = d.pop("turns", UNSET)
        turns: list[SessionTurn] | Unset = UNSET
        if _turns is not UNSET:
            turns = []
            for turns_item_data in _turns:
                turns_item = SessionTurn.from_dict(turns_item_data)

                turns.append(turns_item)

        _files = d.pop("files", UNSET)
        files: list[ReplaySessionTraceResponse200FilesItem] | Unset = UNSET
        if _files is not UNSET:
            files = []
            for files_item_data in _files:
                files_item = ReplaySessionTraceResponse200FilesItem.from_dict(
                    files_item_data
                )

                files.append(files_item)

        _charges = d.pop("charges", UNSET)
        charges: list[ReplaySessionTraceResponse200ChargesItem] | Unset = UNSET
        if _charges is not UNSET:
            charges = []
            for charges_item_data in _charges:
                charges_item = ReplaySessionTraceResponse200ChargesItem.from_dict(
                    charges_item_data
                )

                charges.append(charges_item)

        _tools = d.pop("tools", UNSET)
        tools: list[ReplaySessionTraceResponse200ToolsItem] | Unset = UNSET
        if _tools is not UNSET:
            tools = []
            for tools_item_data in _tools:
                tools_item = ReplaySessionTraceResponse200ToolsItem.from_dict(
                    tools_item_data
                )

                tools.append(tools_item)

        replay_session_trace_response_200 = cls(
            session_id=session_id,
            through=through,
            next_after=next_after,
            events=events,
            turns=turns,
            files=files,
            charges=charges,
            tools=tools,
        )

        replay_session_trace_response_200.additional_properties = d
        return replay_session_trace_response_200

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

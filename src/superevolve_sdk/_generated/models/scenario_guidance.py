from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="ScenarioGuidance")


@_attrs_define
class ScenarioGuidance:
    """Asynchronous user steering directive for a scenario's evolution loop.

    Attributes:
        id (str):
        scenario_id (str):
        message (str):
        scope (str):
        interrupt (bool):
        state (str):
        created_at (datetime.datetime):
        anchor_node_id (None | str | Unset):
        applied_run_id (None | str | Unset):
        applied_node_ids (list[str] | Unset):
        applied_at (datetime.datetime | None | Unset):
    """

    id: str
    scenario_id: str
    message: str
    scope: str
    interrupt: bool
    state: str
    created_at: datetime.datetime
    anchor_node_id: None | str | Unset = UNSET
    applied_run_id: None | str | Unset = UNSET
    applied_node_ids: list[str] | Unset = UNSET
    applied_at: datetime.datetime | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        scenario_id = self.scenario_id

        message = self.message

        scope = self.scope

        interrupt = self.interrupt

        state = self.state

        created_at = self.created_at.isoformat()

        anchor_node_id: None | str | Unset
        if isinstance(self.anchor_node_id, Unset):
            anchor_node_id = UNSET
        else:
            anchor_node_id = self.anchor_node_id

        applied_run_id: None | str | Unset
        if isinstance(self.applied_run_id, Unset):
            applied_run_id = UNSET
        else:
            applied_run_id = self.applied_run_id

        applied_node_ids: list[str] | Unset = UNSET
        if not isinstance(self.applied_node_ids, Unset):
            applied_node_ids = self.applied_node_ids

        applied_at: None | str | Unset
        if isinstance(self.applied_at, Unset):
            applied_at = UNSET
        elif isinstance(self.applied_at, datetime.datetime):
            applied_at = self.applied_at.isoformat()
        else:
            applied_at = self.applied_at

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "scenario_id": scenario_id,
                "message": message,
                "scope": scope,
                "interrupt": interrupt,
                "state": state,
                "created_at": created_at,
            }
        )
        if anchor_node_id is not UNSET:
            field_dict["anchor_node_id"] = anchor_node_id
        if applied_run_id is not UNSET:
            field_dict["applied_run_id"] = applied_run_id
        if applied_node_ids is not UNSET:
            field_dict["applied_node_ids"] = applied_node_ids
        if applied_at is not UNSET:
            field_dict["applied_at"] = applied_at

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = d.pop("id")

        scenario_id = d.pop("scenario_id")

        message = d.pop("message")

        scope = d.pop("scope")

        interrupt = d.pop("interrupt")

        state = d.pop("state")

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        def _parse_anchor_node_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        anchor_node_id = _parse_anchor_node_id(d.pop("anchor_node_id", UNSET))

        def _parse_applied_run_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        applied_run_id = _parse_applied_run_id(d.pop("applied_run_id", UNSET))

        applied_node_ids = cast(list[str], d.pop("applied_node_ids", UNSET))

        def _parse_applied_at(data: object) -> datetime.datetime | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                applied_at_type_0 = datetime.datetime.fromisoformat(data)

                return applied_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None | Unset, data)

        applied_at = _parse_applied_at(d.pop("applied_at", UNSET))

        scenario_guidance = cls(
            id=id,
            scenario_id=scenario_id,
            message=message,
            scope=scope,
            interrupt=interrupt,
            state=state,
            created_at=created_at,
            anchor_node_id=anchor_node_id,
            applied_run_id=applied_run_id,
            applied_node_ids=applied_node_ids,
            applied_at=applied_at,
        )

        scenario_guidance.additional_properties = d
        return scenario_guidance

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

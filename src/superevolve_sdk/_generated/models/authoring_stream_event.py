from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.authoring_stream_event_payload import AuthoringStreamEventPayload


T = TypeVar("T", bound="AuthoringStreamEvent")


@_attrs_define
class AuthoringStreamEvent:
    """
    Attributes:
        job_id (str):
        seq (int):
        type_ (str):
        payload (AuthoringStreamEventPayload):
        created_at (datetime.datetime):
    """

    job_id: str
    seq: int
    type_: str
    payload: AuthoringStreamEventPayload
    created_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        job_id = self.job_id

        seq = self.seq

        type_ = self.type_

        payload = self.payload.to_dict()

        created_at = self.created_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "job_id": job_id,
                "seq": seq,
                "type": type_,
                "payload": payload,
                "created_at": created_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.authoring_stream_event_payload import AuthoringStreamEventPayload

        d = dict(src_dict)
        job_id = d.pop("job_id")

        seq = d.pop("seq")

        type_ = d.pop("type")

        payload = AuthoringStreamEventPayload.from_dict(d.pop("payload"))

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        authoring_stream_event = cls(
            job_id=job_id,
            seq=seq,
            type_=type_,
            payload=payload,
            created_at=created_at,
        )

        authoring_stream_event.additional_properties = d
        return authoring_stream_event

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

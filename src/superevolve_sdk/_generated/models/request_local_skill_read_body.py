from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.request_local_skill_read_body_kind import RequestLocalSkillReadBodyKind

T = TypeVar("T", bound="RequestLocalSkillReadBody")


@_attrs_define
class RequestLocalSkillReadBody:
    """
    Attributes:
        kind (RequestLocalSkillReadBodyKind):
        name (str): The skill's name as `skills` lists it.
    """

    kind: RequestLocalSkillReadBodyKind
    name: str

    def to_dict(self) -> dict[str, Any]:
        kind = self.kind.value

        name = self.name

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "kind": kind,
                "name": name,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        kind = RequestLocalSkillReadBodyKind(d.pop("kind"))

        name = d.pop("name")

        request_local_skill_read_body = cls(
            kind=kind,
            name=name,
        )

        return request_local_skill_read_body

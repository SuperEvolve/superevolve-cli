from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="LocalSkillRead")


@_attrs_define
class LocalSkillRead:
    """A request for the text of one skill on a member's computer.

    Attributes:
        id (str):
        kind (str):
        name (str):
        state (str): `unavailable`: the computer has no such skill any more or cannot read it.
        text (str | Unset): The skill's SKILL.md, once `ready`.
        truncated (bool | Unset): Whether the file is longer than `text`, once `ready`.
    """

    id: str
    kind: str
    name: str
    state: str
    text: str | Unset = UNSET
    truncated: bool | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        kind = self.kind

        name = self.name

        state = self.state

        text = self.text

        truncated = self.truncated

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "kind": kind,
                "name": name,
                "state": state,
            }
        )
        if text is not UNSET:
            field_dict["text"] = text
        if truncated is not UNSET:
            field_dict["truncated"] = truncated

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = d.pop("id")

        kind = d.pop("kind")

        name = d.pop("name")

        state = d.pop("state")

        text = d.pop("text", UNSET)

        truncated = d.pop("truncated", UNSET)

        local_skill_read = cls(
            id=id,
            kind=kind,
            name=name,
            state=state,
            text=text,
            truncated=truncated,
        )

        local_skill_read.additional_properties = d
        return local_skill_read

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

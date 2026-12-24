from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.put_local_machine_body_agents_item_skills_item_source_type import (
    PutLocalMachineBodyAgentsItemSkillsItemSourceType,
)

T = TypeVar("T", bound="PutLocalMachineBodyAgentsItemSkillsItemSource")


@_attrs_define
class PutLocalMachineBodyAgentsItemSkillsItemSource:
    """Where the skill was installed from. Left out for a skill that is the member's own.

    Attributes:
        type_ (PutLocalMachineBodyAgentsItemSkillsItemSourceType):
        name (str): The plugin's name (at most 128 characters), or the GitHub repository as `owner/repo`.
    """

    type_: PutLocalMachineBodyAgentsItemSkillsItemSourceType
    name: str

    def to_dict(self) -> dict[str, Any]:
        type_ = self.type_.value

        name = self.name

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "type": type_,
                "name": name,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        type_ = PutLocalMachineBodyAgentsItemSkillsItemSourceType(d.pop("type"))

        name = d.pop("name")

        put_local_machine_body_agents_item_skills_item_source = cls(
            type_=type_,
            name=name,
        )

        return put_local_machine_body_agents_item_skills_item_source

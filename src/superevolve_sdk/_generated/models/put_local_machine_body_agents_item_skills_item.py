from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.put_local_machine_body_agents_item_skills_item_scope import (
    PutLocalMachineBodyAgentsItemSkillsItemScope,
)

T = TypeVar("T", bound="PutLocalMachineBodyAgentsItemSkillsItem")


@_attrs_define
class PutLocalMachineBodyAgentsItemSkillsItem:
    """
    Attributes:
        name (str):
        description (str):
        scope (PutLocalMachineBodyAgentsItemSkillsItemScope): Read from the home directory (`user`) or from the project
            `se agent connect --project` named (`project`).
    """

    name: str
    description: str
    scope: PutLocalMachineBodyAgentsItemSkillsItemScope

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        description = self.description

        scope = self.scope.value

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
                "description": description,
                "scope": scope,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name")

        description = d.pop("description")

        scope = PutLocalMachineBodyAgentsItemSkillsItemScope(d.pop("scope"))

        put_local_machine_body_agents_item_skills_item = cls(
            name=name,
            description=description,
            scope=scope,
        )

        return put_local_machine_body_agents_item_skills_item

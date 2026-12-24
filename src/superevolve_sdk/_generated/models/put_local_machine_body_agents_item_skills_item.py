from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.put_local_machine_body_agents_item_skills_item_scope import (
    PutLocalMachineBodyAgentsItemSkillsItemScope,
)
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.put_local_machine_body_agents_item_skills_item_source import (
        PutLocalMachineBodyAgentsItemSkillsItemSource,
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
        source (PutLocalMachineBodyAgentsItemSkillsItemSource | Unset): Where the skill was installed from. Left out for
            a skill that is the member's own.
    """

    name: str
    description: str
    scope: PutLocalMachineBodyAgentsItemSkillsItemScope
    source: PutLocalMachineBodyAgentsItemSkillsItemSource | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        description = self.description

        scope = self.scope.value

        source: dict[str, Any] | Unset = UNSET
        if not isinstance(self.source, Unset):
            source = self.source.to_dict()

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
                "description": description,
                "scope": scope,
            }
        )
        if source is not UNSET:
            field_dict["source"] = source

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.put_local_machine_body_agents_item_skills_item_source import (
            PutLocalMachineBodyAgentsItemSkillsItemSource,
        )

        d = dict(src_dict)
        name = d.pop("name")

        description = d.pop("description")

        scope = PutLocalMachineBodyAgentsItemSkillsItemScope(d.pop("scope"))

        _source = d.pop("source", UNSET)
        source: PutLocalMachineBodyAgentsItemSkillsItemSource | Unset
        if isinstance(_source, Unset):
            source = UNSET
        else:
            source = PutLocalMachineBodyAgentsItemSkillsItemSource.from_dict(_source)

        put_local_machine_body_agents_item_skills_item = cls(
            name=name,
            description=description,
            scope=scope,
            source=source,
        )

        return put_local_machine_body_agents_item_skills_item

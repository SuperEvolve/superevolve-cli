from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.put_local_machine_body_agents_item_kind import (
    PutLocalMachineBodyAgentsItemKind,
)

if TYPE_CHECKING:
    from ..models.put_local_machine_body_agents_item_skills_item import (
        PutLocalMachineBodyAgentsItemSkillsItem,
    )


T = TypeVar("T", bound="PutLocalMachineBodyAgentsItem")


@_attrs_define
class PutLocalMachineBodyAgentsItem:
    """
    Attributes:
        kind (PutLocalMachineBodyAgentsItemKind):
        skills (list[PutLocalMachineBodyAgentsItemSkillsItem]):
    """

    kind: PutLocalMachineBodyAgentsItemKind
    skills: list[PutLocalMachineBodyAgentsItemSkillsItem]

    def to_dict(self) -> dict[str, Any]:
        kind = self.kind.value

        skills = []
        for skills_item_data in self.skills:
            skills_item = skills_item_data.to_dict()
            skills.append(skills_item)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "kind": kind,
                "skills": skills,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.put_local_machine_body_agents_item_skills_item import (
            PutLocalMachineBodyAgentsItemSkillsItem,
        )

        d = dict(src_dict)
        kind = PutLocalMachineBodyAgentsItemKind(d.pop("kind"))

        skills = []
        _skills = d.pop("skills")
        for skills_item_data in _skills:
            skills_item = PutLocalMachineBodyAgentsItemSkillsItem.from_dict(
                skills_item_data
            )

            skills.append(skills_item)

        put_local_machine_body_agents_item = cls(
            kind=kind,
            skills=skills,
        )

        return put_local_machine_body_agents_item

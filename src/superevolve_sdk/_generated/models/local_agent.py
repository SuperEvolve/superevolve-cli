from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.local_agent_machine import LocalAgentMachine
    from ..models.local_agent_skills_item import LocalAgentSkillsItem


T = TypeVar("T", bound="LocalAgent")


@_attrs_define
class LocalAgent:
    """An agent on a member's own computer, online now, and the skills it reads.

    Attributes:
        id (str): `<machine id>:<kind>`
        kind (str):
        machine (LocalAgentMachine):
        user_id (None | str): The member who connected it; null for a program key of a team account, which is no
            member's.
        mine (bool): Whether the caller connected it.
        connected_at (datetime.datetime):
        last_seen_at (datetime.datetime):
        skills (list[LocalAgentSkillsItem]):
    """

    id: str
    kind: str
    machine: LocalAgentMachine
    user_id: None | str
    mine: bool
    connected_at: datetime.datetime
    last_seen_at: datetime.datetime
    skills: list[LocalAgentSkillsItem]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        kind = self.kind

        machine = self.machine.to_dict()

        user_id: None | str
        user_id = self.user_id

        mine = self.mine

        connected_at = self.connected_at.isoformat()

        last_seen_at = self.last_seen_at.isoformat()

        skills = []
        for skills_item_data in self.skills:
            skills_item = skills_item_data.to_dict()
            skills.append(skills_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "kind": kind,
                "machine": machine,
                "user_id": user_id,
                "mine": mine,
                "connected_at": connected_at,
                "last_seen_at": last_seen_at,
                "skills": skills,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.local_agent_machine import LocalAgentMachine
        from ..models.local_agent_skills_item import LocalAgentSkillsItem

        d = dict(src_dict)
        id = d.pop("id")

        kind = d.pop("kind")

        machine = LocalAgentMachine.from_dict(d.pop("machine"))

        def _parse_user_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        user_id = _parse_user_id(d.pop("user_id"))

        mine = d.pop("mine")

        connected_at = datetime.datetime.fromisoformat(d.pop("connected_at"))

        last_seen_at = datetime.datetime.fromisoformat(d.pop("last_seen_at"))

        skills = []
        _skills = d.pop("skills")
        for skills_item_data in _skills:
            skills_item = LocalAgentSkillsItem.from_dict(skills_item_data)

            skills.append(skills_item)

        local_agent = cls(
            id=id,
            kind=kind,
            machine=machine,
            user_id=user_id,
            mine=mine,
            connected_at=connected_at,
            last_seen_at=last_seen_at,
            skills=skills,
        )

        local_agent.additional_properties = d
        return local_agent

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

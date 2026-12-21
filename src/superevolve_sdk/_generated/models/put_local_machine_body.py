from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define

if TYPE_CHECKING:
    from ..models.put_local_machine_body_agents_item import (
        PutLocalMachineBodyAgentsItem,
    )


T = TypeVar("T", bound="PutLocalMachineBody")


@_attrs_define
class PutLocalMachineBody:
    """
    Attributes:
        name (str): The computer's name as its owner reads it, such as its host name.
        agents (list[PutLocalMachineBodyAgentsItem]): Each agent kind at most once.
    """

    name: str
    agents: list[PutLocalMachineBodyAgentsItem]

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        agents = []
        for agents_item_data in self.agents:
            agents_item = agents_item_data.to_dict()
            agents.append(agents_item)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
                "agents": agents,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.put_local_machine_body_agents_item import (
            PutLocalMachineBodyAgentsItem,
        )

        d = dict(src_dict)
        name = d.pop("name")

        agents = []
        _agents = d.pop("agents")
        for agents_item_data in _agents:
            agents_item = PutLocalMachineBodyAgentsItem.from_dict(agents_item_data)

            agents.append(agents_item)

        put_local_machine_body = cls(
            name=name,
            agents=agents,
        )

        return put_local_machine_body

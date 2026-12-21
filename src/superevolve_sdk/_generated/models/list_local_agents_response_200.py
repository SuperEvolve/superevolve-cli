from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.local_agent import LocalAgent


T = TypeVar("T", bound="ListLocalAgentsResponse200")


@_attrs_define
class ListLocalAgentsResponse200:
    """
    Attributes:
        agents (list[LocalAgent]):
        heartbeat_seconds (int):
        offline_after_seconds (int):
    """

    agents: list[LocalAgent]
    heartbeat_seconds: int
    offline_after_seconds: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        agents = []
        for agents_item_data in self.agents:
            agents_item = agents_item_data.to_dict()
            agents.append(agents_item)

        heartbeat_seconds = self.heartbeat_seconds

        offline_after_seconds = self.offline_after_seconds

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "agents": agents,
                "heartbeat_seconds": heartbeat_seconds,
                "offline_after_seconds": offline_after_seconds,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.local_agent import LocalAgent

        d = dict(src_dict)
        agents = []
        _agents = d.pop("agents")
        for agents_item_data in _agents:
            agents_item = LocalAgent.from_dict(agents_item_data)

            agents.append(agents_item)

        heartbeat_seconds = d.pop("heartbeat_seconds")

        offline_after_seconds = d.pop("offline_after_seconds")

        list_local_agents_response_200 = cls(
            agents=agents,
            heartbeat_seconds=heartbeat_seconds,
            offline_after_seconds=offline_after_seconds,
        )

        list_local_agents_response_200.additional_properties = d
        return list_local_agents_response_200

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

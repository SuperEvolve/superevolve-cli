from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="PutLocalMachineResponse200")


@_attrs_define
class PutLocalMachineResponse200:
    """
    Attributes:
        workspace_id (str): The workspace the computer is connected in; its disconnect names it in X-Workspace-Id.
        machine_id (str):
        name (str):
        agents (list[str]):
        heartbeat_seconds (int):
        offline_after_seconds (int):
    """

    workspace_id: str
    machine_id: str
    name: str
    agents: list[str]
    heartbeat_seconds: int
    offline_after_seconds: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        workspace_id = self.workspace_id

        machine_id = self.machine_id

        name = self.name

        agents = self.agents

        heartbeat_seconds = self.heartbeat_seconds

        offline_after_seconds = self.offline_after_seconds

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "workspace_id": workspace_id,
                "machine_id": machine_id,
                "name": name,
                "agents": agents,
                "heartbeat_seconds": heartbeat_seconds,
                "offline_after_seconds": offline_after_seconds,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        workspace_id = d.pop("workspace_id")

        machine_id = d.pop("machine_id")

        name = d.pop("name")

        agents = cast(list[str], d.pop("agents"))

        heartbeat_seconds = d.pop("heartbeat_seconds")

        offline_after_seconds = d.pop("offline_after_seconds")

        put_local_machine_response_200 = cls(
            workspace_id=workspace_id,
            machine_id=machine_id,
            name=name,
            agents=agents,
            heartbeat_seconds=heartbeat_seconds,
            offline_after_seconds=offline_after_seconds,
        )

        put_local_machine_response_200.additional_properties = d
        return put_local_machine_response_200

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

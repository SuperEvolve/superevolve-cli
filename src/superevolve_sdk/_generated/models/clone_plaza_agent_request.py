from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.clone_plaza_agent_request_agent import ClonePlazaAgentRequestAgent
from ..types import UNSET, Unset

T = TypeVar("T", bound="ClonePlazaAgentRequest")


@_attrs_define
class ClonePlazaAgentRequest:
    """
    Attributes:
        name (str | Unset): Target harness name in the caller's workspace (defaults to the preset name)
        version (str | Unset): Preset version tag, vN, or latest (defaults to latest)
        agent (ClonePlazaAgentRequestAgent | Unset): The driver the harness runs with in the workspace; defaults to the
            agent's own (`agent`), the only one the platform has run it with. Any other is taken as on a push, unverified.
        message (str | Unset):
    """

    name: str | Unset = UNSET
    version: str | Unset = UNSET
    agent: ClonePlazaAgentRequestAgent | Unset = UNSET
    message: str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        version = self.version

        agent: str | Unset = UNSET
        if not isinstance(self.agent, Unset):
            agent = self.agent.value

        message = self.message

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if name is not UNSET:
            field_dict["name"] = name
        if version is not UNSET:
            field_dict["version"] = version
        if agent is not UNSET:
            field_dict["agent"] = agent
        if message is not UNSET:
            field_dict["message"] = message

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name", UNSET)

        version = d.pop("version", UNSET)

        _agent = d.pop("agent", UNSET)
        agent: ClonePlazaAgentRequestAgent | Unset
        if isinstance(_agent, Unset):
            agent = UNSET
        else:
            agent = ClonePlazaAgentRequestAgent(_agent)

        message = d.pop("message", UNSET)

        clone_plaza_agent_request = cls(
            name=name,
            version=version,
            agent=agent,
            message=message,
        )

        return clone_plaza_agent_request

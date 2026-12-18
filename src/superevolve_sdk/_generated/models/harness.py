from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.harness_version import HarnessVersion


T = TypeVar("T", bound="Harness")


@_attrs_define
class Harness:
    """
    Attributes:
        workspace_id (str):
        name (str):
        latest_version (int):
        agent (None | str):
        latest_sha256 (None | str):
        created_at (datetime.datetime):
        updated_at (datetime.datetime):
        versions (list[HarnessVersion] | Unset):
    """

    workspace_id: str
    name: str
    latest_version: int
    agent: None | str
    latest_sha256: None | str
    created_at: datetime.datetime
    updated_at: datetime.datetime
    versions: list[HarnessVersion] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        workspace_id = self.workspace_id

        name = self.name

        latest_version = self.latest_version

        agent: None | str
        agent = self.agent

        latest_sha256: None | str
        latest_sha256 = self.latest_sha256

        created_at = self.created_at.isoformat()

        updated_at = self.updated_at.isoformat()

        versions: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.versions, Unset):
            versions = []
            for versions_item_data in self.versions:
                versions_item = versions_item_data.to_dict()
                versions.append(versions_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "workspace_id": workspace_id,
                "name": name,
                "latest_version": latest_version,
                "agent": agent,
                "latest_sha256": latest_sha256,
                "created_at": created_at,
                "updated_at": updated_at,
            }
        )
        if versions is not UNSET:
            field_dict["versions"] = versions

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.harness_version import HarnessVersion

        d = dict(src_dict)
        workspace_id = d.pop("workspace_id")

        name = d.pop("name")

        latest_version = d.pop("latest_version")

        def _parse_agent(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        agent = _parse_agent(d.pop("agent"))

        def _parse_latest_sha256(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        latest_sha256 = _parse_latest_sha256(d.pop("latest_sha256"))

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        updated_at = datetime.datetime.fromisoformat(d.pop("updated_at"))

        _versions = d.pop("versions", UNSET)
        versions: list[HarnessVersion] | Unset = UNSET
        if _versions is not UNSET:
            versions = []
            for versions_item_data in _versions:
                versions_item = HarnessVersion.from_dict(versions_item_data)

                versions.append(versions_item)

        harness = cls(
            workspace_id=workspace_id,
            name=name,
            latest_version=latest_version,
            agent=agent,
            latest_sha256=latest_sha256,
            created_at=created_at,
            updated_at=updated_at,
            versions=versions,
        )

        harness.additional_properties = d
        return harness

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

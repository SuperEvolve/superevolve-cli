from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.harness_display_metadata import HarnessDisplayMetadata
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
        portable (bool | Unset):
        compatible_drivers (list[str] | Unset):
        source (str | Unset):
        source_repo (None | str | Unset):
        source_ref (None | str | Unset):
        source_commit (None | str | Unset):
        source_subpath (None | str | Unset):
        source_preset_name (None | str | Unset):
        source_preset_version (None | str | Unset):
        display_metadata (HarnessDisplayMetadata | Unset):
        versions (list[HarnessVersion] | Unset):
    """

    workspace_id: str
    name: str
    latest_version: int
    agent: None | str
    latest_sha256: None | str
    created_at: datetime.datetime
    updated_at: datetime.datetime
    portable: bool | Unset = UNSET
    compatible_drivers: list[str] | Unset = UNSET
    source: str | Unset = UNSET
    source_repo: None | str | Unset = UNSET
    source_ref: None | str | Unset = UNSET
    source_commit: None | str | Unset = UNSET
    source_subpath: None | str | Unset = UNSET
    source_preset_name: None | str | Unset = UNSET
    source_preset_version: None | str | Unset = UNSET
    display_metadata: HarnessDisplayMetadata | Unset = UNSET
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

        portable = self.portable

        compatible_drivers: list[str] | Unset = UNSET
        if not isinstance(self.compatible_drivers, Unset):
            compatible_drivers = self.compatible_drivers

        source = self.source

        source_repo: None | str | Unset
        if isinstance(self.source_repo, Unset):
            source_repo = UNSET
        else:
            source_repo = self.source_repo

        source_ref: None | str | Unset
        if isinstance(self.source_ref, Unset):
            source_ref = UNSET
        else:
            source_ref = self.source_ref

        source_commit: None | str | Unset
        if isinstance(self.source_commit, Unset):
            source_commit = UNSET
        else:
            source_commit = self.source_commit

        source_subpath: None | str | Unset
        if isinstance(self.source_subpath, Unset):
            source_subpath = UNSET
        else:
            source_subpath = self.source_subpath

        source_preset_name: None | str | Unset
        if isinstance(self.source_preset_name, Unset):
            source_preset_name = UNSET
        else:
            source_preset_name = self.source_preset_name

        source_preset_version: None | str | Unset
        if isinstance(self.source_preset_version, Unset):
            source_preset_version = UNSET
        else:
            source_preset_version = self.source_preset_version

        display_metadata: dict[str, Any] | Unset = UNSET
        if not isinstance(self.display_metadata, Unset):
            display_metadata = self.display_metadata.to_dict()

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
        if portable is not UNSET:
            field_dict["portable"] = portable
        if compatible_drivers is not UNSET:
            field_dict["compatible_drivers"] = compatible_drivers
        if source is not UNSET:
            field_dict["source"] = source
        if source_repo is not UNSET:
            field_dict["source_repo"] = source_repo
        if source_ref is not UNSET:
            field_dict["source_ref"] = source_ref
        if source_commit is not UNSET:
            field_dict["source_commit"] = source_commit
        if source_subpath is not UNSET:
            field_dict["source_subpath"] = source_subpath
        if source_preset_name is not UNSET:
            field_dict["source_preset_name"] = source_preset_name
        if source_preset_version is not UNSET:
            field_dict["source_preset_version"] = source_preset_version
        if display_metadata is not UNSET:
            field_dict["display_metadata"] = display_metadata
        if versions is not UNSET:
            field_dict["versions"] = versions

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.harness_display_metadata import HarnessDisplayMetadata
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

        portable = d.pop("portable", UNSET)

        compatible_drivers = cast(list[str], d.pop("compatible_drivers", UNSET))

        source = d.pop("source", UNSET)

        def _parse_source_repo(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        source_repo = _parse_source_repo(d.pop("source_repo", UNSET))

        def _parse_source_ref(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        source_ref = _parse_source_ref(d.pop("source_ref", UNSET))

        def _parse_source_commit(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        source_commit = _parse_source_commit(d.pop("source_commit", UNSET))

        def _parse_source_subpath(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        source_subpath = _parse_source_subpath(d.pop("source_subpath", UNSET))

        def _parse_source_preset_name(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        source_preset_name = _parse_source_preset_name(
            d.pop("source_preset_name", UNSET)
        )

        def _parse_source_preset_version(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        source_preset_version = _parse_source_preset_version(
            d.pop("source_preset_version", UNSET)
        )

        _display_metadata = d.pop("display_metadata", UNSET)
        display_metadata: HarnessDisplayMetadata | Unset
        if isinstance(_display_metadata, Unset):
            display_metadata = UNSET
        else:
            display_metadata = HarnessDisplayMetadata.from_dict(_display_metadata)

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
            portable=portable,
            compatible_drivers=compatible_drivers,
            source=source,
            source_repo=source_repo,
            source_ref=source_ref,
            source_commit=source_commit,
            source_subpath=source_subpath,
            source_preset_name=source_preset_name,
            source_preset_version=source_preset_version,
            display_metadata=display_metadata,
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

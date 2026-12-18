from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.plaza_agent_detail_display_metadata import (
        PlazaAgentDetailDisplayMetadata,
    )
    from ..models.plaza_agent_detail_files_item import PlazaAgentDetailFilesItem
    from ..models.plaza_agent_version import PlazaAgentVersion


T = TypeVar("T", bound="PlazaAgentDetail")


@_attrs_define
class PlazaAgentDetail:
    """
    Attributes:
        name (str):
        latest_version (int):
        version_tag (str):
        candidate_id (str):
        sha256 (str):
        agent (str):
        portable (bool):
        compatible_drivers (list[str]):
        description (str):
        display_metadata (PlazaAgentDetailDisplayMetadata):
        created_at (datetime.datetime):
        updated_at (datetime.datetime):
        mounted_at (str):
        files (list[PlazaAgentDetailFilesItem]):
        versions (list[PlazaAgentVersion]):
        source_repo (None | str | Unset):
        source_ref (None | str | Unset):
        source_commit (None | str | Unset):
        source_subpath (None | str | Unset):
        yanked_at (datetime.datetime | None | Unset):
        yanked_reason (None | str | Unset):
    """

    name: str
    latest_version: int
    version_tag: str
    candidate_id: str
    sha256: str
    agent: str
    portable: bool
    compatible_drivers: list[str]
    description: str
    display_metadata: PlazaAgentDetailDisplayMetadata
    created_at: datetime.datetime
    updated_at: datetime.datetime
    mounted_at: str
    files: list[PlazaAgentDetailFilesItem]
    versions: list[PlazaAgentVersion]
    source_repo: None | str | Unset = UNSET
    source_ref: None | str | Unset = UNSET
    source_commit: None | str | Unset = UNSET
    source_subpath: None | str | Unset = UNSET
    yanked_at: datetime.datetime | None | Unset = UNSET
    yanked_reason: None | str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        latest_version = self.latest_version

        version_tag = self.version_tag

        candidate_id = self.candidate_id

        sha256 = self.sha256

        agent = self.agent

        portable = self.portable

        compatible_drivers = self.compatible_drivers

        description = self.description

        display_metadata = self.display_metadata.to_dict()

        created_at = self.created_at.isoformat()

        updated_at = self.updated_at.isoformat()

        mounted_at = self.mounted_at

        files = []
        for files_item_data in self.files:
            files_item = files_item_data.to_dict()
            files.append(files_item)

        versions = []
        for versions_item_data in self.versions:
            versions_item = versions_item_data.to_dict()
            versions.append(versions_item)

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

        yanked_at: None | str | Unset
        if isinstance(self.yanked_at, Unset):
            yanked_at = UNSET
        elif isinstance(self.yanked_at, datetime.datetime):
            yanked_at = self.yanked_at.isoformat()
        else:
            yanked_at = self.yanked_at

        yanked_reason: None | str | Unset
        if isinstance(self.yanked_reason, Unset):
            yanked_reason = UNSET
        else:
            yanked_reason = self.yanked_reason

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "latest_version": latest_version,
                "version_tag": version_tag,
                "candidate_id": candidate_id,
                "sha256": sha256,
                "agent": agent,
                "portable": portable,
                "compatible_drivers": compatible_drivers,
                "description": description,
                "display_metadata": display_metadata,
                "created_at": created_at,
                "updated_at": updated_at,
                "mounted_at": mounted_at,
                "files": files,
                "versions": versions,
            }
        )
        if source_repo is not UNSET:
            field_dict["source_repo"] = source_repo
        if source_ref is not UNSET:
            field_dict["source_ref"] = source_ref
        if source_commit is not UNSET:
            field_dict["source_commit"] = source_commit
        if source_subpath is not UNSET:
            field_dict["source_subpath"] = source_subpath
        if yanked_at is not UNSET:
            field_dict["yanked_at"] = yanked_at
        if yanked_reason is not UNSET:
            field_dict["yanked_reason"] = yanked_reason

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.plaza_agent_detail_display_metadata import (
            PlazaAgentDetailDisplayMetadata,
        )
        from ..models.plaza_agent_detail_files_item import PlazaAgentDetailFilesItem
        from ..models.plaza_agent_version import PlazaAgentVersion

        d = dict(src_dict)
        name = d.pop("name")

        latest_version = d.pop("latest_version")

        version_tag = d.pop("version_tag")

        candidate_id = d.pop("candidate_id")

        sha256 = d.pop("sha256")

        agent = d.pop("agent")

        portable = d.pop("portable")

        compatible_drivers = cast(list[str], d.pop("compatible_drivers"))

        description = d.pop("description")

        display_metadata = PlazaAgentDetailDisplayMetadata.from_dict(
            d.pop("display_metadata")
        )

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        updated_at = datetime.datetime.fromisoformat(d.pop("updated_at"))

        mounted_at = d.pop("mounted_at")

        files = []
        _files = d.pop("files")
        for files_item_data in _files:
            files_item = PlazaAgentDetailFilesItem.from_dict(files_item_data)

            files.append(files_item)

        versions = []
        _versions = d.pop("versions")
        for versions_item_data in _versions:
            versions_item = PlazaAgentVersion.from_dict(versions_item_data)

            versions.append(versions_item)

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

        def _parse_yanked_at(data: object) -> datetime.datetime | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                yanked_at_type_0 = datetime.datetime.fromisoformat(data)

                return yanked_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None | Unset, data)

        yanked_at = _parse_yanked_at(d.pop("yanked_at", UNSET))

        def _parse_yanked_reason(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        yanked_reason = _parse_yanked_reason(d.pop("yanked_reason", UNSET))

        plaza_agent_detail = cls(
            name=name,
            latest_version=latest_version,
            version_tag=version_tag,
            candidate_id=candidate_id,
            sha256=sha256,
            agent=agent,
            portable=portable,
            compatible_drivers=compatible_drivers,
            description=description,
            display_metadata=display_metadata,
            created_at=created_at,
            updated_at=updated_at,
            mounted_at=mounted_at,
            files=files,
            versions=versions,
            source_repo=source_repo,
            source_ref=source_ref,
            source_commit=source_commit,
            source_subpath=source_subpath,
            yanked_at=yanked_at,
            yanked_reason=yanked_reason,
        )

        plaza_agent_detail.additional_properties = d
        return plaza_agent_detail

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

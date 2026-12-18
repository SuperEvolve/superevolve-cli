from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.harness_version_display_metadata import HarnessVersionDisplayMetadata
    from ..models.harness_version_files_item import HarnessVersionFilesItem


T = TypeVar("T", bound="HarnessVersion")


@_attrs_define
class HarnessVersion:
    """
    Attributes:
        workspace_id (str):
        name (str):
        version (int):
        candidate_id (str):
        sha256 (str):
        agent (str):
        source (str):
        message (None | str):
        snapshot_id (None | str): The Molt snapshot an `evolve` version is; null for the others.
        publication_id (None | str): The approval Molt recorded an `evolve` version for; null for the others.
        created_by (str):
        created_at (datetime.datetime):
        portable (bool | Unset):
        compatible_drivers (list[str] | Unset):
        source_repo (None | str | Unset):
        source_ref (None | str | Unset):
        source_commit (None | str | Unset):
        source_subpath (None | str | Unset):
        source_preset_name (None | str | Unset):
        source_preset_version (None | str | Unset):
        display_metadata (HarnessVersionDisplayMetadata | Unset):
        created (bool | Unset):
        file_count (int | Unset):
        top_level (list[str] | Unset):
        mounted_at (str | Unset):
        files (list[HarnessVersionFilesItem] | Unset):
    """

    workspace_id: str
    name: str
    version: int
    candidate_id: str
    sha256: str
    agent: str
    source: str
    message: None | str
    snapshot_id: None | str
    publication_id: None | str
    created_by: str
    created_at: datetime.datetime
    portable: bool | Unset = UNSET
    compatible_drivers: list[str] | Unset = UNSET
    source_repo: None | str | Unset = UNSET
    source_ref: None | str | Unset = UNSET
    source_commit: None | str | Unset = UNSET
    source_subpath: None | str | Unset = UNSET
    source_preset_name: None | str | Unset = UNSET
    source_preset_version: None | str | Unset = UNSET
    display_metadata: HarnessVersionDisplayMetadata | Unset = UNSET
    created: bool | Unset = UNSET
    file_count: int | Unset = UNSET
    top_level: list[str] | Unset = UNSET
    mounted_at: str | Unset = UNSET
    files: list[HarnessVersionFilesItem] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        workspace_id = self.workspace_id

        name = self.name

        version = self.version

        candidate_id = self.candidate_id

        sha256 = self.sha256

        agent = self.agent

        source = self.source

        message: None | str
        message = self.message

        snapshot_id: None | str
        snapshot_id = self.snapshot_id

        publication_id: None | str
        publication_id = self.publication_id

        created_by = self.created_by

        created_at = self.created_at.isoformat()

        portable = self.portable

        compatible_drivers: list[str] | Unset = UNSET
        if not isinstance(self.compatible_drivers, Unset):
            compatible_drivers = self.compatible_drivers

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

        created = self.created

        file_count = self.file_count

        top_level: list[str] | Unset = UNSET
        if not isinstance(self.top_level, Unset):
            top_level = self.top_level

        mounted_at = self.mounted_at

        files: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.files, Unset):
            files = []
            for files_item_data in self.files:
                files_item = files_item_data.to_dict()
                files.append(files_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "workspace_id": workspace_id,
                "name": name,
                "version": version,
                "candidate_id": candidate_id,
                "sha256": sha256,
                "agent": agent,
                "source": source,
                "message": message,
                "snapshot_id": snapshot_id,
                "publication_id": publication_id,
                "created_by": created_by,
                "created_at": created_at,
            }
        )
        if portable is not UNSET:
            field_dict["portable"] = portable
        if compatible_drivers is not UNSET:
            field_dict["compatible_drivers"] = compatible_drivers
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
        if created is not UNSET:
            field_dict["created"] = created
        if file_count is not UNSET:
            field_dict["file_count"] = file_count
        if top_level is not UNSET:
            field_dict["top_level"] = top_level
        if mounted_at is not UNSET:
            field_dict["mounted_at"] = mounted_at
        if files is not UNSET:
            field_dict["files"] = files

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.harness_version_display_metadata import (
            HarnessVersionDisplayMetadata,
        )
        from ..models.harness_version_files_item import HarnessVersionFilesItem

        d = dict(src_dict)
        workspace_id = d.pop("workspace_id")

        name = d.pop("name")

        version = d.pop("version")

        candidate_id = d.pop("candidate_id")

        sha256 = d.pop("sha256")

        agent = d.pop("agent")

        source = d.pop("source")

        def _parse_message(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        message = _parse_message(d.pop("message"))

        def _parse_snapshot_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        snapshot_id = _parse_snapshot_id(d.pop("snapshot_id"))

        def _parse_publication_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        publication_id = _parse_publication_id(d.pop("publication_id"))

        created_by = d.pop("created_by")

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        portable = d.pop("portable", UNSET)

        compatible_drivers = cast(list[str], d.pop("compatible_drivers", UNSET))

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
        display_metadata: HarnessVersionDisplayMetadata | Unset
        if isinstance(_display_metadata, Unset):
            display_metadata = UNSET
        else:
            display_metadata = HarnessVersionDisplayMetadata.from_dict(
                _display_metadata
            )

        created = d.pop("created", UNSET)

        file_count = d.pop("file_count", UNSET)

        top_level = cast(list[str], d.pop("top_level", UNSET))

        mounted_at = d.pop("mounted_at", UNSET)

        _files = d.pop("files", UNSET)
        files: list[HarnessVersionFilesItem] | Unset = UNSET
        if _files is not UNSET:
            files = []
            for files_item_data in _files:
                files_item = HarnessVersionFilesItem.from_dict(files_item_data)

                files.append(files_item)

        harness_version = cls(
            workspace_id=workspace_id,
            name=name,
            version=version,
            candidate_id=candidate_id,
            sha256=sha256,
            agent=agent,
            source=source,
            message=message,
            snapshot_id=snapshot_id,
            publication_id=publication_id,
            created_by=created_by,
            created_at=created_at,
            portable=portable,
            compatible_drivers=compatible_drivers,
            source_repo=source_repo,
            source_ref=source_ref,
            source_commit=source_commit,
            source_subpath=source_subpath,
            source_preset_name=source_preset_name,
            source_preset_version=source_preset_version,
            display_metadata=display_metadata,
            created=created,
            file_count=file_count,
            top_level=top_level,
            mounted_at=mounted_at,
            files=files,
        )

        harness_version.additional_properties = d
        return harness_version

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

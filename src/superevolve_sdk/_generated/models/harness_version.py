from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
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

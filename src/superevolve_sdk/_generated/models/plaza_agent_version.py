from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.plaza_agent_version_display_metadata import (
        PlazaAgentVersionDisplayMetadata,
    )


T = TypeVar("T", bound="PlazaAgentVersion")


@_attrs_define
class PlazaAgentVersion:
    """
    Attributes:
        preset_version_id (str):
        name (str):
        version (int):
        version_tag (str):
        candidate_id (str):
        sha256 (str):
        agent (str):
        portable (bool):
        compatible_drivers (list[str]):
        description (str):
        display_metadata (PlazaAgentVersionDisplayMetadata):
        created_by (str):
        created_at (datetime.datetime):
        source_repo (None | str | Unset):
        source_ref (None | str | Unset):
        source_commit (None | str | Unset):
        source_subpath (None | str | Unset):
        yanked_at (datetime.datetime | None | Unset):
        yanked_reason (None | str | Unset):
        created (bool | Unset):
        file_count (int | Unset):
        top_level (list[str] | Unset):
        mounted_at (str | Unset):
    """

    preset_version_id: str
    name: str
    version: int
    version_tag: str
    candidate_id: str
    sha256: str
    agent: str
    portable: bool
    compatible_drivers: list[str]
    description: str
    display_metadata: PlazaAgentVersionDisplayMetadata
    created_by: str
    created_at: datetime.datetime
    source_repo: None | str | Unset = UNSET
    source_ref: None | str | Unset = UNSET
    source_commit: None | str | Unset = UNSET
    source_subpath: None | str | Unset = UNSET
    yanked_at: datetime.datetime | None | Unset = UNSET
    yanked_reason: None | str | Unset = UNSET
    created: bool | Unset = UNSET
    file_count: int | Unset = UNSET
    top_level: list[str] | Unset = UNSET
    mounted_at: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        preset_version_id = self.preset_version_id

        name = self.name

        version = self.version

        version_tag = self.version_tag

        candidate_id = self.candidate_id

        sha256 = self.sha256

        agent = self.agent

        portable = self.portable

        compatible_drivers = self.compatible_drivers

        description = self.description

        display_metadata = self.display_metadata.to_dict()

        created_by = self.created_by

        created_at = self.created_at.isoformat()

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

        created = self.created

        file_count = self.file_count

        top_level: list[str] | Unset = UNSET
        if not isinstance(self.top_level, Unset):
            top_level = self.top_level

        mounted_at = self.mounted_at

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "preset_version_id": preset_version_id,
                "name": name,
                "version": version,
                "version_tag": version_tag,
                "candidate_id": candidate_id,
                "sha256": sha256,
                "agent": agent,
                "portable": portable,
                "compatible_drivers": compatible_drivers,
                "description": description,
                "display_metadata": display_metadata,
                "created_by": created_by,
                "created_at": created_at,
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
        if created is not UNSET:
            field_dict["created"] = created
        if file_count is not UNSET:
            field_dict["file_count"] = file_count
        if top_level is not UNSET:
            field_dict["top_level"] = top_level
        if mounted_at is not UNSET:
            field_dict["mounted_at"] = mounted_at

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.plaza_agent_version_display_metadata import (
            PlazaAgentVersionDisplayMetadata,
        )

        d = dict(src_dict)
        preset_version_id = d.pop("preset_version_id")

        name = d.pop("name")

        version = d.pop("version")

        version_tag = d.pop("version_tag")

        candidate_id = d.pop("candidate_id")

        sha256 = d.pop("sha256")

        agent = d.pop("agent")

        portable = d.pop("portable")

        compatible_drivers = cast(list[str], d.pop("compatible_drivers"))

        description = d.pop("description")

        display_metadata = PlazaAgentVersionDisplayMetadata.from_dict(
            d.pop("display_metadata")
        )

        created_by = d.pop("created_by")

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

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

        created = d.pop("created", UNSET)

        file_count = d.pop("file_count", UNSET)

        top_level = cast(list[str], d.pop("top_level", UNSET))

        mounted_at = d.pop("mounted_at", UNSET)

        plaza_agent_version = cls(
            preset_version_id=preset_version_id,
            name=name,
            version=version,
            version_tag=version_tag,
            candidate_id=candidate_id,
            sha256=sha256,
            agent=agent,
            portable=portable,
            compatible_drivers=compatible_drivers,
            description=description,
            display_metadata=display_metadata,
            created_by=created_by,
            created_at=created_at,
            source_repo=source_repo,
            source_ref=source_ref,
            source_commit=source_commit,
            source_subpath=source_subpath,
            yanked_at=yanked_at,
            yanked_reason=yanked_reason,
            created=created,
            file_count=file_count,
            top_level=top_level,
            mounted_at=mounted_at,
        )

        plaza_agent_version.additional_properties = d
        return plaza_agent_version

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

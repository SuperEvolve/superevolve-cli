from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.dataset_version_splits import DatasetVersionSplits


T = TypeVar("T", bound="DatasetVersion")


@_attrs_define
class DatasetVersion:
    """
    Attributes:
        workspace_id (str):
        name (str):
        version (int):
        sha256 (str): The uploaded package's sha256.
        size (int):
        tasks (int):
        splits (DatasetVersionSplits): Each split's task count.
        holdout (list[str]): Held-out splits are always evaluated in full (tasks and limit are refused). Their runs
            answer aggregate scores and stable error codes only.
        description (str):
        runtime (None | str):
        created_at (datetime.datetime):
        stored (str):
        split_source (str):
        version_tag (str | Unset):
        is_default (bool | Unset):
        version_id (str | Unset):
        commit_sha (None | str | Unset):
        commit_message (str | Unset):
        parent_version_id (None | str | Unset):
        verified (bool | Unset):
        verified_at (datetime.datetime | None | Unset):
    """

    workspace_id: str
    name: str
    version: int
    sha256: str
    size: int
    tasks: int
    splits: DatasetVersionSplits
    holdout: list[str]
    description: str
    runtime: None | str
    created_at: datetime.datetime
    stored: str
    split_source: str
    version_tag: str | Unset = UNSET
    is_default: bool | Unset = UNSET
    version_id: str | Unset = UNSET
    commit_sha: None | str | Unset = UNSET
    commit_message: str | Unset = UNSET
    parent_version_id: None | str | Unset = UNSET
    verified: bool | Unset = UNSET
    verified_at: datetime.datetime | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        workspace_id = self.workspace_id

        name = self.name

        version = self.version

        sha256 = self.sha256

        size = self.size

        tasks = self.tasks

        splits = self.splits.to_dict()

        holdout = self.holdout

        description = self.description

        runtime: None | str
        runtime = self.runtime

        created_at = self.created_at.isoformat()

        stored = self.stored

        split_source = self.split_source

        version_tag = self.version_tag

        is_default = self.is_default

        version_id = self.version_id

        commit_sha: None | str | Unset
        if isinstance(self.commit_sha, Unset):
            commit_sha = UNSET
        else:
            commit_sha = self.commit_sha

        commit_message = self.commit_message

        parent_version_id: None | str | Unset
        if isinstance(self.parent_version_id, Unset):
            parent_version_id = UNSET
        else:
            parent_version_id = self.parent_version_id

        verified = self.verified

        verified_at: None | str | Unset
        if isinstance(self.verified_at, Unset):
            verified_at = UNSET
        elif isinstance(self.verified_at, datetime.datetime):
            verified_at = self.verified_at.isoformat()
        else:
            verified_at = self.verified_at

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "workspace_id": workspace_id,
                "name": name,
                "version": version,
                "sha256": sha256,
                "size": size,
                "tasks": tasks,
                "splits": splits,
                "holdout": holdout,
                "description": description,
                "runtime": runtime,
                "created_at": created_at,
                "stored": stored,
                "split_source": split_source,
            }
        )
        if version_tag is not UNSET:
            field_dict["version_tag"] = version_tag
        if is_default is not UNSET:
            field_dict["is_default"] = is_default
        if version_id is not UNSET:
            field_dict["version_id"] = version_id
        if commit_sha is not UNSET:
            field_dict["commit_sha"] = commit_sha
        if commit_message is not UNSET:
            field_dict["commit_message"] = commit_message
        if parent_version_id is not UNSET:
            field_dict["parent_version_id"] = parent_version_id
        if verified is not UNSET:
            field_dict["verified"] = verified
        if verified_at is not UNSET:
            field_dict["verified_at"] = verified_at

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.dataset_version_splits import DatasetVersionSplits

        d = dict(src_dict)
        workspace_id = d.pop("workspace_id")

        name = d.pop("name")

        version = d.pop("version")

        sha256 = d.pop("sha256")

        size = d.pop("size")

        tasks = d.pop("tasks")

        splits = DatasetVersionSplits.from_dict(d.pop("splits"))

        holdout = cast(list[str], d.pop("holdout"))

        description = d.pop("description")

        def _parse_runtime(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        runtime = _parse_runtime(d.pop("runtime"))

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        stored = d.pop("stored")

        split_source = d.pop("split_source")

        version_tag = d.pop("version_tag", UNSET)

        is_default = d.pop("is_default", UNSET)

        version_id = d.pop("version_id", UNSET)

        def _parse_commit_sha(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        commit_sha = _parse_commit_sha(d.pop("commit_sha", UNSET))

        commit_message = d.pop("commit_message", UNSET)

        def _parse_parent_version_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        parent_version_id = _parse_parent_version_id(d.pop("parent_version_id", UNSET))

        verified = d.pop("verified", UNSET)

        def _parse_verified_at(data: object) -> datetime.datetime | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                verified_at_type_0 = datetime.datetime.fromisoformat(data)

                return verified_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None | Unset, data)

        verified_at = _parse_verified_at(d.pop("verified_at", UNSET))

        dataset_version = cls(
            workspace_id=workspace_id,
            name=name,
            version=version,
            sha256=sha256,
            size=size,
            tasks=tasks,
            splits=splits,
            holdout=holdout,
            description=description,
            runtime=runtime,
            created_at=created_at,
            stored=stored,
            split_source=split_source,
            version_tag=version_tag,
            is_default=is_default,
            version_id=version_id,
            commit_sha=commit_sha,
            commit_message=commit_message,
            parent_version_id=parent_version_id,
            verified=verified,
            verified_at=verified_at,
        )

        dataset_version.additional_properties = d
        return dataset_version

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

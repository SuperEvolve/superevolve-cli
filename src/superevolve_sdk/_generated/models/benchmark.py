from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.benchmark_display_metadata import BenchmarkDisplayMetadata
    from ..models.benchmark_source import BenchmarkSource
    from ..models.benchmark_splits import BenchmarkSplits


T = TypeVar("T", bound="Benchmark")


@_attrs_define
class Benchmark:
    """
    Attributes:
        workspace_id (None | str):
        name (str):
        owner (str): `builtin` for a platform preset, else the account id.
        description (str):
        version (int): The default version's internal sequence number.
        version_id (str): The latest version's id. Named in place of the benchmark's name (`startEvalRun`,
            `listBenchmarkTasks`), it stays that version when another is published.
        versions (list[int]): The versions not deleted. A preset's version the plaza registry yanked is in no listing
            and no lookup by name, number or tag; its id still names it, so what started on it goes on.
        holdout (list[str]):
        runtime (None | str):
        updated_at (datetime.datetime): When the latest version was registered.
        splits (BenchmarkSplits):
        version_tag (str | Unset): The default version string (e.g. 0.1.0, 0.12, v1.0).
        default_version (str | Unset): The current default version string served when version is omitted.
        version_tags (list[str] | Unset):
        commit_sha (None | str | Unset):
        commit_message (str | Unset):
        verified (bool | Unset):
        source (BenchmarkSource | None | Unset): The latest version's Git source; null when it was not imported from
            Git.
        display_metadata (BenchmarkDisplayMetadata | None | Unset): The latest version's plaza metadata; null when it
            has none.
    """

    workspace_id: None | str
    name: str
    owner: str
    description: str
    version: int
    version_id: str
    versions: list[int]
    holdout: list[str]
    runtime: None | str
    updated_at: datetime.datetime
    splits: BenchmarkSplits
    version_tag: str | Unset = UNSET
    default_version: str | Unset = UNSET
    version_tags: list[str] | Unset = UNSET
    commit_sha: None | str | Unset = UNSET
    commit_message: str | Unset = UNSET
    verified: bool | Unset = UNSET
    source: BenchmarkSource | None | Unset = UNSET
    display_metadata: BenchmarkDisplayMetadata | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.benchmark_display_metadata import BenchmarkDisplayMetadata
        from ..models.benchmark_source import BenchmarkSource

        workspace_id: None | str
        workspace_id = self.workspace_id

        name = self.name

        owner = self.owner

        description = self.description

        version = self.version

        version_id = self.version_id

        versions = self.versions

        holdout = self.holdout

        runtime: None | str
        runtime = self.runtime

        updated_at = self.updated_at.isoformat()

        splits = self.splits.to_dict()

        version_tag = self.version_tag

        default_version = self.default_version

        version_tags: list[str] | Unset = UNSET
        if not isinstance(self.version_tags, Unset):
            version_tags = self.version_tags

        commit_sha: None | str | Unset
        if isinstance(self.commit_sha, Unset):
            commit_sha = UNSET
        else:
            commit_sha = self.commit_sha

        commit_message = self.commit_message

        verified = self.verified

        source: dict[str, Any] | None | Unset
        if isinstance(self.source, Unset):
            source = UNSET
        elif isinstance(self.source, BenchmarkSource):
            source = self.source.to_dict()
        else:
            source = self.source

        display_metadata: dict[str, Any] | None | Unset
        if isinstance(self.display_metadata, Unset):
            display_metadata = UNSET
        elif isinstance(self.display_metadata, BenchmarkDisplayMetadata):
            display_metadata = self.display_metadata.to_dict()
        else:
            display_metadata = self.display_metadata

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "workspace_id": workspace_id,
                "name": name,
                "owner": owner,
                "description": description,
                "version": version,
                "version_id": version_id,
                "versions": versions,
                "holdout": holdout,
                "runtime": runtime,
                "updated_at": updated_at,
                "splits": splits,
            }
        )
        if version_tag is not UNSET:
            field_dict["version_tag"] = version_tag
        if default_version is not UNSET:
            field_dict["default_version"] = default_version
        if version_tags is not UNSET:
            field_dict["version_tags"] = version_tags
        if commit_sha is not UNSET:
            field_dict["commit_sha"] = commit_sha
        if commit_message is not UNSET:
            field_dict["commit_message"] = commit_message
        if verified is not UNSET:
            field_dict["verified"] = verified
        if source is not UNSET:
            field_dict["source"] = source
        if display_metadata is not UNSET:
            field_dict["display_metadata"] = display_metadata

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.benchmark_display_metadata import BenchmarkDisplayMetadata
        from ..models.benchmark_source import BenchmarkSource
        from ..models.benchmark_splits import BenchmarkSplits

        d = dict(src_dict)

        def _parse_workspace_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        workspace_id = _parse_workspace_id(d.pop("workspace_id"))

        name = d.pop("name")

        owner = d.pop("owner")

        description = d.pop("description")

        version = d.pop("version")

        version_id = d.pop("version_id")

        versions = cast(list[int], d.pop("versions"))

        holdout = cast(list[str], d.pop("holdout"))

        def _parse_runtime(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        runtime = _parse_runtime(d.pop("runtime"))

        updated_at = datetime.datetime.fromisoformat(d.pop("updated_at"))

        splits = BenchmarkSplits.from_dict(d.pop("splits"))

        version_tag = d.pop("version_tag", UNSET)

        default_version = d.pop("default_version", UNSET)

        version_tags = cast(list[str], d.pop("version_tags", UNSET))

        def _parse_commit_sha(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        commit_sha = _parse_commit_sha(d.pop("commit_sha", UNSET))

        commit_message = d.pop("commit_message", UNSET)

        verified = d.pop("verified", UNSET)

        def _parse_source(data: object) -> BenchmarkSource | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                source_type_0 = BenchmarkSource.from_dict(data)

                return source_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(BenchmarkSource | None | Unset, data)

        source = _parse_source(d.pop("source", UNSET))

        def _parse_display_metadata(
            data: object,
        ) -> BenchmarkDisplayMetadata | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                display_metadata_type_0 = BenchmarkDisplayMetadata.from_dict(data)

                return display_metadata_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(BenchmarkDisplayMetadata | None | Unset, data)

        display_metadata = _parse_display_metadata(d.pop("display_metadata", UNSET))

        benchmark = cls(
            workspace_id=workspace_id,
            name=name,
            owner=owner,
            description=description,
            version=version,
            version_id=version_id,
            versions=versions,
            holdout=holdout,
            runtime=runtime,
            updated_at=updated_at,
            splits=splits,
            version_tag=version_tag,
            default_version=default_version,
            version_tags=version_tags,
            commit_sha=commit_sha,
            commit_message=commit_message,
            verified=verified,
            source=source,
            display_metadata=display_metadata,
        )

        benchmark.additional_properties = d
        return benchmark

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

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.begin_dataset_upload_request_auto_split_type_0 import (
        BeginDatasetUploadRequestAutoSplitType0,
    )
    from ..models.benchmark_display_metadata import BenchmarkDisplayMetadata


T = TypeVar("T", bound="BeginDatasetUploadRequest")


@_attrs_define
class BeginDatasetUploadRequest:
    """
    Attributes:
        name (str):
        size (int): The package's size in bytes.
        sha256 (str):
        description (None | str | Unset):
        runtime (None | str | Unset): A runtime of GET /v1/runtimes the tasks run on unless a run names another.
        version_tag (None | str | Unset): Optional immutable lightweight SemVer tag (e.g. v0.1, v0.2-smoke, v1.0). Auto-
            incremented when omitted.
        commit_sha (None | str | Unset): Optional source revision supplied by an importer. No local repository is
            required.
        commit_message (None | str | Unset): Optional changelog note for this version.
        source_repo (None | str | Unset): Optional Git repository the package was imported from (a URL or owner/repo),
            as the uploader states it: the service neither fetches nor checks it. Given with `source_subpath`; `source_ref`
            and `source_subpath` are refused without it (`invalid_request`). The catalog answers the three, with
            `commit_sha`, as `source`.
        source_ref (None | str | Unset): Optional tag or branch of `source_repo` the package was taken at.
        source_subpath (None | str | Unset): The directory of `source_repo` the package was taken from, `.` for its
            root.
        display_metadata (BenchmarkDisplayMetadata | None | Unset):
        auto_split (BeginDatasetUploadRequestAutoSplitType0 | None | Unset): Split by ratios when the package has no
            splits.json: each new task, in an order fixed by its id and the seed, goes to the split furthest below its
            share, within each value of the `stratify` fields of task.toml's [metadata]; a task of an earlier version stays
            where it was.
    """

    name: str
    size: int
    sha256: str
    description: None | str | Unset = UNSET
    runtime: None | str | Unset = UNSET
    version_tag: None | str | Unset = UNSET
    commit_sha: None | str | Unset = UNSET
    commit_message: None | str | Unset = UNSET
    source_repo: None | str | Unset = UNSET
    source_ref: None | str | Unset = UNSET
    source_subpath: None | str | Unset = UNSET
    display_metadata: BenchmarkDisplayMetadata | None | Unset = UNSET
    auto_split: BeginDatasetUploadRequestAutoSplitType0 | None | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.begin_dataset_upload_request_auto_split_type_0 import (
            BeginDatasetUploadRequestAutoSplitType0,
        )
        from ..models.benchmark_display_metadata import BenchmarkDisplayMetadata

        name = self.name

        size = self.size

        sha256 = self.sha256

        description: None | str | Unset
        if isinstance(self.description, Unset):
            description = UNSET
        else:
            description = self.description

        runtime: None | str | Unset
        if isinstance(self.runtime, Unset):
            runtime = UNSET
        else:
            runtime = self.runtime

        version_tag: None | str | Unset
        if isinstance(self.version_tag, Unset):
            version_tag = UNSET
        else:
            version_tag = self.version_tag

        commit_sha: None | str | Unset
        if isinstance(self.commit_sha, Unset):
            commit_sha = UNSET
        else:
            commit_sha = self.commit_sha

        commit_message: None | str | Unset
        if isinstance(self.commit_message, Unset):
            commit_message = UNSET
        else:
            commit_message = self.commit_message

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

        source_subpath: None | str | Unset
        if isinstance(self.source_subpath, Unset):
            source_subpath = UNSET
        else:
            source_subpath = self.source_subpath

        display_metadata: dict[str, Any] | None | Unset
        if isinstance(self.display_metadata, Unset):
            display_metadata = UNSET
        elif isinstance(self.display_metadata, BenchmarkDisplayMetadata):
            display_metadata = self.display_metadata.to_dict()
        else:
            display_metadata = self.display_metadata

        auto_split: dict[str, Any] | None | Unset
        if isinstance(self.auto_split, Unset):
            auto_split = UNSET
        elif isinstance(self.auto_split, BeginDatasetUploadRequestAutoSplitType0):
            auto_split = self.auto_split.to_dict()
        else:
            auto_split = self.auto_split

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
                "size": size,
                "sha256": sha256,
            }
        )
        if description is not UNSET:
            field_dict["description"] = description
        if runtime is not UNSET:
            field_dict["runtime"] = runtime
        if version_tag is not UNSET:
            field_dict["version_tag"] = version_tag
        if commit_sha is not UNSET:
            field_dict["commit_sha"] = commit_sha
        if commit_message is not UNSET:
            field_dict["commit_message"] = commit_message
        if source_repo is not UNSET:
            field_dict["source_repo"] = source_repo
        if source_ref is not UNSET:
            field_dict["source_ref"] = source_ref
        if source_subpath is not UNSET:
            field_dict["source_subpath"] = source_subpath
        if display_metadata is not UNSET:
            field_dict["display_metadata"] = display_metadata
        if auto_split is not UNSET:
            field_dict["auto_split"] = auto_split

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.begin_dataset_upload_request_auto_split_type_0 import (
            BeginDatasetUploadRequestAutoSplitType0,
        )
        from ..models.benchmark_display_metadata import BenchmarkDisplayMetadata

        d = dict(src_dict)
        name = d.pop("name")

        size = d.pop("size")

        sha256 = d.pop("sha256")

        def _parse_description(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        description = _parse_description(d.pop("description", UNSET))

        def _parse_runtime(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        runtime = _parse_runtime(d.pop("runtime", UNSET))

        def _parse_version_tag(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        version_tag = _parse_version_tag(d.pop("version_tag", UNSET))

        def _parse_commit_sha(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        commit_sha = _parse_commit_sha(d.pop("commit_sha", UNSET))

        def _parse_commit_message(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        commit_message = _parse_commit_message(d.pop("commit_message", UNSET))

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

        def _parse_source_subpath(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        source_subpath = _parse_source_subpath(d.pop("source_subpath", UNSET))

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

        def _parse_auto_split(
            data: object,
        ) -> BeginDatasetUploadRequestAutoSplitType0 | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                auto_split_type_0 = BeginDatasetUploadRequestAutoSplitType0.from_dict(
                    data
                )

                return auto_split_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(BeginDatasetUploadRequestAutoSplitType0 | None | Unset, data)

        auto_split = _parse_auto_split(d.pop("auto_split", UNSET))

        begin_dataset_upload_request = cls(
            name=name,
            size=size,
            sha256=sha256,
            description=description,
            runtime=runtime,
            version_tag=version_tag,
            commit_sha=commit_sha,
            commit_message=commit_message,
            source_repo=source_repo,
            source_ref=source_ref,
            source_subpath=source_subpath,
            display_metadata=display_metadata,
            auto_split=auto_split,
        )

        return begin_dataset_upload_request

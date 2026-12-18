from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.benchmark_task_detail_files_item import BenchmarkTaskDetailFilesItem
    from ..models.benchmark_task_detail_metadata import BenchmarkTaskDetailMetadata
    from ..models.benchmark_task_detail_versions_item import (
        BenchmarkTaskDetailVersionsItem,
    )


T = TypeVar("T", bound="BenchmarkTaskDetail")


@_attrs_define
class BenchmarkTaskDetail:
    """
    Attributes:
        name (str):
        workspace_id (str):
        version_id (str):
        version (int):
        task_id (str):
        split (str):
        digest (str): SHA-256 of task file contents and execution bits
        sha256 (str): SHA-256 of the stored archive for download
        size (int):
        metadata (BenchmarkTaskDetailMetadata):
        instruction (None | str): Preview of instruction.md, up to 256 KiB.
        instruction_truncated (bool):
        files (list[BenchmarkTaskDetailFilesItem]):
        versions (list[BenchmarkTaskDetailVersionsItem]):
    """

    name: str
    workspace_id: str
    version_id: str
    version: int
    task_id: str
    split: str
    digest: str
    sha256: str
    size: int
    metadata: BenchmarkTaskDetailMetadata
    instruction: None | str
    instruction_truncated: bool
    files: list[BenchmarkTaskDetailFilesItem]
    versions: list[BenchmarkTaskDetailVersionsItem]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        workspace_id = self.workspace_id

        version_id = self.version_id

        version = self.version

        task_id = self.task_id

        split = self.split

        digest = self.digest

        sha256 = self.sha256

        size = self.size

        metadata = self.metadata.to_dict()

        instruction: None | str
        instruction = self.instruction

        instruction_truncated = self.instruction_truncated

        files = []
        for files_item_data in self.files:
            files_item = files_item_data.to_dict()
            files.append(files_item)

        versions = []
        for versions_item_data in self.versions:
            versions_item = versions_item_data.to_dict()
            versions.append(versions_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "workspace_id": workspace_id,
                "version_id": version_id,
                "version": version,
                "task_id": task_id,
                "split": split,
                "digest": digest,
                "sha256": sha256,
                "size": size,
                "metadata": metadata,
                "instruction": instruction,
                "instruction_truncated": instruction_truncated,
                "files": files,
                "versions": versions,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.benchmark_task_detail_files_item import (
            BenchmarkTaskDetailFilesItem,
        )
        from ..models.benchmark_task_detail_metadata import BenchmarkTaskDetailMetadata
        from ..models.benchmark_task_detail_versions_item import (
            BenchmarkTaskDetailVersionsItem,
        )

        d = dict(src_dict)
        name = d.pop("name")

        workspace_id = d.pop("workspace_id")

        version_id = d.pop("version_id")

        version = d.pop("version")

        task_id = d.pop("task_id")

        split = d.pop("split")

        digest = d.pop("digest")

        sha256 = d.pop("sha256")

        size = d.pop("size")

        metadata = BenchmarkTaskDetailMetadata.from_dict(d.pop("metadata"))

        def _parse_instruction(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        instruction = _parse_instruction(d.pop("instruction"))

        instruction_truncated = d.pop("instruction_truncated")

        files = []
        _files = d.pop("files")
        for files_item_data in _files:
            files_item = BenchmarkTaskDetailFilesItem.from_dict(files_item_data)

            files.append(files_item)

        versions = []
        _versions = d.pop("versions")
        for versions_item_data in _versions:
            versions_item = BenchmarkTaskDetailVersionsItem.from_dict(
                versions_item_data
            )

            versions.append(versions_item)

        benchmark_task_detail = cls(
            name=name,
            workspace_id=workspace_id,
            version_id=version_id,
            version=version,
            task_id=task_id,
            split=split,
            digest=digest,
            sha256=sha256,
            size=size,
            metadata=metadata,
            instruction=instruction,
            instruction_truncated=instruction_truncated,
            files=files,
            versions=versions,
        )

        benchmark_task_detail.additional_properties = d
        return benchmark_task_detail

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

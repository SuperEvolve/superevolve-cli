from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="BenchmarkTaskRevision")


@_attrs_define
class BenchmarkTaskRevision:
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
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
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

        benchmark_task_revision = cls(
            name=name,
            workspace_id=workspace_id,
            version_id=version_id,
            version=version,
            task_id=task_id,
            split=split,
            digest=digest,
            sha256=sha256,
            size=size,
        )

        benchmark_task_revision.additional_properties = d
        return benchmark_task_revision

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

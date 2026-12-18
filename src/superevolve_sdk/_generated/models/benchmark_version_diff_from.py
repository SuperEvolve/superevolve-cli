from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="BenchmarkVersionDiffFrom")


@_attrs_define
class BenchmarkVersionDiffFrom:
    """
    Attributes:
        version (int):
        version_tag (str):
        version_id (str):
        commit_sha (None | str):
        commit_message (str):
    """

    version: int
    version_tag: str
    version_id: str
    commit_sha: None | str
    commit_message: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        version = self.version

        version_tag = self.version_tag

        version_id = self.version_id

        commit_sha: None | str
        commit_sha = self.commit_sha

        commit_message = self.commit_message

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "version": version,
                "version_tag": version_tag,
                "version_id": version_id,
                "commit_sha": commit_sha,
                "commit_message": commit_message,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        version = d.pop("version")

        version_tag = d.pop("version_tag")

        version_id = d.pop("version_id")

        def _parse_commit_sha(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        commit_sha = _parse_commit_sha(d.pop("commit_sha"))

        commit_message = d.pop("commit_message")

        benchmark_version_diff_from = cls(
            version=version,
            version_tag=version_tag,
            version_id=version_id,
            commit_sha=commit_sha,
            commit_message=commit_message,
        )

        benchmark_version_diff_from.additional_properties = d
        return benchmark_version_diff_from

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

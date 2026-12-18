from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="SessionFileVersion")


@_attrs_define
class SessionFileVersion:
    """
    Attributes:
        root (str): Where a published file is: `conversation`, the conversation's own directory, where the agent works
            and uploads land; `member`, the member's own folder `/root/files`, which every conversation of the member
            shares.
        path (str): Relative to the root, with `/`.
        size (int):
        sha256 (str):
    """

    root: str
    path: str
    size: int
    sha256: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        root = self.root

        path = self.path

        size = self.size

        sha256 = self.sha256

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "root": root,
                "path": path,
                "size": size,
                "sha256": sha256,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        root = d.pop("root")

        path = d.pop("path")

        size = d.pop("size")

        sha256 = d.pop("sha256")

        session_file_version = cls(
            root=root,
            path=path,
            size=size,
            sha256=sha256,
        )

        session_file_version.additional_properties = d
        return session_file_version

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

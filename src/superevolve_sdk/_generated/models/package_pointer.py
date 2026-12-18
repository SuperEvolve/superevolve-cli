from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="PackagePointer")


@_attrs_define
class PackagePointer:
    """Which version of a package a channel points at, as its maintainers published it

    Attributes:
        package (str): The package's name (`agent-packages`)
        channel (str):
        sha256 (str): The SHA-256 of the bundle's bytes, lowercase hex; also its name in `GET /v1/packages/agent-
            packages/bundles/{sha256}`
        size_bytes (int):
        source_commit (str): The commit of the package's repository the bundle was built from
        published_at (datetime.datetime): When the channel was moved to this version
    """

    package: str
    channel: str
    sha256: str
    size_bytes: int
    source_commit: str
    published_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        package = self.package

        channel = self.channel

        sha256 = self.sha256

        size_bytes = self.size_bytes

        source_commit = self.source_commit

        published_at = self.published_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "package": package,
                "channel": channel,
                "sha256": sha256,
                "size_bytes": size_bytes,
                "source_commit": source_commit,
                "published_at": published_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        package = d.pop("package")

        channel = d.pop("channel")

        sha256 = d.pop("sha256")

        size_bytes = d.pop("size_bytes")

        source_commit = d.pop("source_commit")

        published_at = datetime.datetime.fromisoformat(d.pop("published_at"))

        package_pointer = cls(
            package=package,
            channel=channel,
            sha256=sha256,
            size_bytes=size_bytes,
            source_commit=source_commit,
            published_at=published_at,
        )

        package_pointer.additional_properties = d
        return package_pointer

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

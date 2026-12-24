from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="SetDefaultBenchmarkVersionResponse200")


@_attrs_define
class SetDefaultBenchmarkVersionResponse200:
    """
    Attributes:
        name (str):
        default_version (str):
        version (int):
        version_tag (str):
        version_id (str):
        is_default (bool):
    """

    name: str
    default_version: str
    version: int
    version_tag: str
    version_id: str
    is_default: bool
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        default_version = self.default_version

        version = self.version

        version_tag = self.version_tag

        version_id = self.version_id

        is_default = self.is_default

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "default_version": default_version,
                "version": version,
                "version_tag": version_tag,
                "version_id": version_id,
                "is_default": is_default,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name")

        default_version = d.pop("default_version")

        version = d.pop("version")

        version_tag = d.pop("version_tag")

        version_id = d.pop("version_id")

        is_default = d.pop("is_default")

        set_default_benchmark_version_response_200 = cls(
            name=name,
            default_version=default_version,
            version=version,
            version_tag=version_tag,
            version_id=version_id,
            is_default=is_default,
        )

        set_default_benchmark_version_response_200.additional_properties = d
        return set_default_benchmark_version_response_200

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

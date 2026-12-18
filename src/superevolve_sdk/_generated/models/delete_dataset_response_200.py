from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="DeleteDatasetResponse200")


@_attrs_define
class DeleteDatasetResponse200:
    """
    Attributes:
        name (str):
        deleted_versions (list[int]):
        remaining (list[int]):
    """

    name: str
    deleted_versions: list[int]
    remaining: list[int]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        deleted_versions = self.deleted_versions

        remaining = self.remaining

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "deleted_versions": deleted_versions,
                "remaining": remaining,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name")

        deleted_versions = cast(list[int], d.pop("deleted_versions"))

        remaining = cast(list[int], d.pop("remaining"))

        delete_dataset_response_200 = cls(
            name=name,
            deleted_versions=deleted_versions,
            remaining=remaining,
        )

        delete_dataset_response_200.additional_properties = d
        return delete_dataset_response_200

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

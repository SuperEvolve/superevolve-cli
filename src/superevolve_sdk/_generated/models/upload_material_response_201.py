from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="UploadMaterialResponse201")


@_attrs_define
class UploadMaterialResponse201:
    """
    Attributes:
        material_id (str):
        filename (str):
        url (str):
        size_bytes (int):
        sha256 (str):
    """

    material_id: str
    filename: str
    url: str
    size_bytes: int
    sha256: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        material_id = self.material_id

        filename = self.filename

        url = self.url

        size_bytes = self.size_bytes

        sha256 = self.sha256

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "material_id": material_id,
                "filename": filename,
                "url": url,
                "size_bytes": size_bytes,
                "sha256": sha256,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        material_id = d.pop("material_id")

        filename = d.pop("filename")

        url = d.pop("url")

        size_bytes = d.pop("size_bytes")

        sha256 = d.pop("sha256")

        upload_material_response_201 = cls(
            material_id=material_id,
            filename=filename,
            url=url,
            size_bytes=size_bytes,
            sha256=sha256,
        )

        upload_material_response_201.additional_properties = d
        return upload_material_response_201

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

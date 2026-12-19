from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="PlazaSubmissionManifestErrorType1")


@_attrs_define
class PlazaSubmissionManifestErrorType1:
    """
    Attributes:
        code (str):
        manifest_path (str):
        message (str):
    """

    code: str
    manifest_path: str
    message: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        code = self.code

        manifest_path = self.manifest_path

        message = self.message

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "code": code,
                "manifest_path": manifest_path,
                "message": message,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        code = d.pop("code")

        manifest_path = d.pop("manifest_path")

        message = d.pop("message")

        plaza_submission_manifest_error_type_1 = cls(
            code=code,
            manifest_path=manifest_path,
            message=message,
        )

        plaza_submission_manifest_error_type_1.additional_properties = d
        return plaza_submission_manifest_error_type_1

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

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="SignInOptionsLegal")


@_attrs_define
class SignInOptionsLegal:
    """
    Attributes:
        terms_version (str):
        privacy_version (str):
    """

    terms_version: str
    privacy_version: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        terms_version = self.terms_version

        privacy_version = self.privacy_version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "terms_version": terms_version,
                "privacy_version": privacy_version,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        terms_version = d.pop("terms_version")

        privacy_version = d.pop("privacy_version")

        sign_in_options_legal = cls(
            terms_version=terms_version,
            privacy_version=privacy_version,
        )

        sign_in_options_legal.additional_properties = d
        return sign_in_options_legal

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

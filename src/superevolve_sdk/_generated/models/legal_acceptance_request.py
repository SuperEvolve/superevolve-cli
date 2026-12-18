from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.legal_acceptance_request_method import LegalAcceptanceRequestMethod

T = TypeVar("T", bound="LegalAcceptanceRequest")


@_attrs_define
class LegalAcceptanceRequest:
    """
    Attributes:
        terms_version (str):
        privacy_version (str):
        method (LegalAcceptanceRequestMethod): How the user signed in when they accepted
    """

    terms_version: str
    privacy_version: str
    method: LegalAcceptanceRequestMethod

    def to_dict(self) -> dict[str, Any]:
        terms_version = self.terms_version

        privacy_version = self.privacy_version

        method = self.method.value

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "terms_version": terms_version,
                "privacy_version": privacy_version,
                "method": method,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        terms_version = d.pop("terms_version")

        privacy_version = d.pop("privacy_version")

        method = LegalAcceptanceRequestMethod(d.pop("method"))

        legal_acceptance_request = cls(
            terms_version=terms_version,
            privacy_version=privacy_version,
            method=method,
        )

        return legal_acceptance_request

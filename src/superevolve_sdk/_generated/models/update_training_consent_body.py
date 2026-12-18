from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.update_training_consent_body_training_consent_default import (
    UpdateTrainingConsentBodyTrainingConsentDefault,
)

T = TypeVar("T", bound="UpdateTrainingConsentBody")


@_attrs_define
class UpdateTrainingConsentBody:
    """
    Attributes:
        training_consent_default (UpdateTrainingConsentBodyTrainingConsentDefault):
    """

    training_consent_default: UpdateTrainingConsentBodyTrainingConsentDefault
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        training_consent_default = self.training_consent_default.value

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "training_consent_default": training_consent_default,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        training_consent_default = UpdateTrainingConsentBodyTrainingConsentDefault(
            d.pop("training_consent_default")
        )

        update_training_consent_body = cls(
            training_consent_default=training_consent_default,
        )

        update_training_consent_body.additional_properties = d
        return update_training_consent_body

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

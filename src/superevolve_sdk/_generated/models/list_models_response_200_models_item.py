from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="ListModelsResponse200ModelsItem")


@_attrs_define
class ListModelsResponse200ModelsItem:
    """
    Attributes:
        id (str): Canonical `provider/model` identifier accepted by an evaluation run.
        provider (str):
        model (str):
        wires (list[str]): Protocols the gateway provides for this model.
        is_default (bool):
    """

    id: str
    provider: str
    model: str
    wires: list[str]
    is_default: bool
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        provider = self.provider

        model = self.model

        wires = self.wires

        is_default = self.is_default

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "provider": provider,
                "model": model,
                "wires": wires,
                "is_default": is_default,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = d.pop("id")

        provider = d.pop("provider")

        model = d.pop("model")

        wires = cast(list[str], d.pop("wires"))

        is_default = d.pop("is_default")

        list_models_response_200_models_item = cls(
            id=id,
            provider=provider,
            model=model,
            wires=wires,
            is_default=is_default,
        )

        list_models_response_200_models_item.additional_properties = d
        return list_models_response_200_models_item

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

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="ListAccountApiKeysResponse200KeysItem")


@_attrs_define
class ListAccountApiKeysResponse200KeysItem:
    """
    Attributes:
        key_id (str):
        name (None | str):
        eval_splits (list[str] | None):
        models (bool):
        approves_versions (bool):
        enabled (bool):
    """

    key_id: str
    name: None | str
    eval_splits: list[str] | None
    models: bool
    approves_versions: bool
    enabled: bool
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        key_id = self.key_id

        name: None | str
        name = self.name

        eval_splits: list[str] | None
        if isinstance(self.eval_splits, list):
            eval_splits = self.eval_splits

        else:
            eval_splits = self.eval_splits

        models = self.models

        approves_versions = self.approves_versions

        enabled = self.enabled

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "key_id": key_id,
                "name": name,
                "eval_splits": eval_splits,
                "models": models,
                "approves_versions": approves_versions,
                "enabled": enabled,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        key_id = d.pop("key_id")

        def _parse_name(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        name = _parse_name(d.pop("name"))

        def _parse_eval_splits(data: object) -> list[str] | None:
            if data is None:
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                eval_splits_type_0 = cast(list[str], data)

                return eval_splits_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[str] | None, data)

        eval_splits = _parse_eval_splits(d.pop("eval_splits"))

        models = d.pop("models")

        approves_versions = d.pop("approves_versions")

        enabled = d.pop("enabled")

        list_account_api_keys_response_200_keys_item = cls(
            key_id=key_id,
            name=name,
            eval_splits=eval_splits,
            models=models,
            approves_versions=approves_versions,
            enabled=enabled,
        )

        list_account_api_keys_response_200_keys_item.additional_properties = d
        return list_account_api_keys_response_200_keys_item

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

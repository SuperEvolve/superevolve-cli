from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.create_account_api_key_response_201_cli_env import (
        CreateAccountApiKeyResponse201CliEnv,
    )


T = TypeVar("T", bound="CreateAccountApiKeyResponse201")


@_attrs_define
class CreateAccountApiKeyResponse201:
    """
    Attributes:
        key_id (str):
        key (str):
        name (str):
        eval_splits (list[str] | None):
        models (bool):
        cli_env (CreateAccountApiKeyResponse201CliEnv): Public service addresses for the CLI. Supply the returned key
            separately as SE_KEY.
        approves_versions (bool):
        model_base_url (str | Unset): Direct model gateway origin for a key with inference access, without a version
            prefix.
    """

    key_id: str
    key: str
    name: str
    eval_splits: list[str] | None
    models: bool
    cli_env: CreateAccountApiKeyResponse201CliEnv
    approves_versions: bool
    model_base_url: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        key_id = self.key_id

        key = self.key

        name = self.name

        eval_splits: list[str] | None
        if isinstance(self.eval_splits, list):
            eval_splits = self.eval_splits

        else:
            eval_splits = self.eval_splits

        models = self.models

        cli_env = self.cli_env.to_dict()

        approves_versions = self.approves_versions

        model_base_url = self.model_base_url

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "key_id": key_id,
                "key": key,
                "name": name,
                "eval_splits": eval_splits,
                "models": models,
                "cli_env": cli_env,
                "approves_versions": approves_versions,
            }
        )
        if model_base_url is not UNSET:
            field_dict["model_base_url"] = model_base_url

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.create_account_api_key_response_201_cli_env import (
            CreateAccountApiKeyResponse201CliEnv,
        )

        d = dict(src_dict)
        key_id = d.pop("key_id")

        key = d.pop("key")

        name = d.pop("name")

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

        cli_env = CreateAccountApiKeyResponse201CliEnv.from_dict(d.pop("cli_env"))

        approves_versions = d.pop("approves_versions")

        model_base_url = d.pop("model_base_url", UNSET)

        create_account_api_key_response_201 = cls(
            key_id=key_id,
            key=key,
            name=name,
            eval_splits=eval_splits,
            models=models,
            cli_env=cli_env,
            approves_versions=approves_versions,
            model_base_url=model_base_url,
        )

        create_account_api_key_response_201.additional_properties = d
        return create_account_api_key_response_201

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

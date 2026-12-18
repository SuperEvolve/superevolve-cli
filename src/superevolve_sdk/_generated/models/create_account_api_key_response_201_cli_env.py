from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="CreateAccountApiKeyResponse201CliEnv")


@_attrs_define
class CreateAccountApiKeyResponse201CliEnv:
    """Public service addresses for the CLI. Supply the returned key separately as SE_KEY.

    Attributes:
        se_api (str):
        se_eval_api (str):
        se_autobench_api (str):
        se_molt_api (str):
    """

    se_api: str
    se_eval_api: str
    se_autobench_api: str
    se_molt_api: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        se_api = self.se_api

        se_eval_api = self.se_eval_api

        se_autobench_api = self.se_autobench_api

        se_molt_api = self.se_molt_api

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "SE_API": se_api,
                "SE_EVAL_API": se_eval_api,
                "SE_AUTOBENCH_API": se_autobench_api,
                "SE_MOLT_API": se_molt_api,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        se_api = d.pop("SE_API")

        se_eval_api = d.pop("SE_EVAL_API")

        se_autobench_api = d.pop("SE_AUTOBENCH_API")

        se_molt_api = d.pop("SE_MOLT_API")

        create_account_api_key_response_201_cli_env = cls(
            se_api=se_api,
            se_eval_api=se_eval_api,
            se_autobench_api=se_autobench_api,
            se_molt_api=se_molt_api,
        )

        create_account_api_key_response_201_cli_env.additional_properties = d
        return create_account_api_key_response_201_cli_env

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

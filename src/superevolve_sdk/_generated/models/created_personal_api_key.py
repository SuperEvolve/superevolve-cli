from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.created_personal_api_key_account import CreatedPersonalApiKeyAccount
    from ..models.created_personal_api_key_cli_env import CreatedPersonalApiKeyCliEnv
    from ..models.created_personal_api_key_user import CreatedPersonalApiKeyUser


T = TypeVar("T", bound="CreatedPersonalApiKey")


@_attrs_define
class CreatedPersonalApiKey:
    """The key the se command line made after its sign-in, as createAccountApiKey answers a key, the account it is in and
    the person who approved the sign-in

        Attributes:
            key_id (str):
            key (str):
            name (str):
            eval_splits (None): Every split
            models (bool): True, the personal defaults
            approves_versions (bool): False, the personal defaults
            cli_env (CreatedPersonalApiKeyCliEnv): Public service addresses for the CLI. Supply the returned key separately
                as SE_KEY.
            model_base_url (str): Direct model gateway origin, without a version prefix.
            account (CreatedPersonalApiKeyAccount): The person's personal account, which the key is in
            user (CreatedPersonalApiKeyUser): The person who approved the sign-in on the console
    """

    key_id: str
    key: str
    name: str
    eval_splits: None
    models: bool
    approves_versions: bool
    cli_env: CreatedPersonalApiKeyCliEnv
    model_base_url: str
    account: CreatedPersonalApiKeyAccount
    user: CreatedPersonalApiKeyUser
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        key_id = self.key_id

        key = self.key

        name = self.name

        eval_splits = self.eval_splits

        models = self.models

        approves_versions = self.approves_versions

        cli_env = self.cli_env.to_dict()

        model_base_url = self.model_base_url

        account = self.account.to_dict()

        user = self.user.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "key_id": key_id,
                "key": key,
                "name": name,
                "eval_splits": eval_splits,
                "models": models,
                "approves_versions": approves_versions,
                "cli_env": cli_env,
                "model_base_url": model_base_url,
                "account": account,
                "user": user,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.created_personal_api_key_account import (
            CreatedPersonalApiKeyAccount,
        )
        from ..models.created_personal_api_key_cli_env import (
            CreatedPersonalApiKeyCliEnv,
        )
        from ..models.created_personal_api_key_user import CreatedPersonalApiKeyUser

        d = dict(src_dict)
        key_id = d.pop("key_id")

        key = d.pop("key")

        name = d.pop("name")

        eval_splits = d.pop("eval_splits")

        models = d.pop("models")

        approves_versions = d.pop("approves_versions")

        cli_env = CreatedPersonalApiKeyCliEnv.from_dict(d.pop("cli_env"))

        model_base_url = d.pop("model_base_url")

        account = CreatedPersonalApiKeyAccount.from_dict(d.pop("account"))

        user = CreatedPersonalApiKeyUser.from_dict(d.pop("user"))

        created_personal_api_key = cls(
            key_id=key_id,
            key=key,
            name=name,
            eval_splits=eval_splits,
            models=models,
            approves_versions=approves_versions,
            cli_env=cli_env,
            model_base_url=model_base_url,
            account=account,
            user=user,
        )

        created_personal_api_key.additional_properties = d
        return created_personal_api_key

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

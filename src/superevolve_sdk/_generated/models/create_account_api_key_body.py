from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="CreateAccountApiKeyBody")


@_attrs_define
class CreateAccountApiKeyBody:
    """
    Attributes:
        name (str):
        eval_splits (list[str] | Unset):
        models (bool | Unset): Allow direct inference through the model gateway. The catalog and delegated work do not
            require direct inference.
        approves_versions (bool | Unset): Allow approval and rollback of versions. Disabled by default for new keys.
            Default: False.
    """

    name: str
    eval_splits: list[str] | Unset = UNSET
    models: bool | Unset = UNSET
    approves_versions: bool | Unset = False

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        eval_splits: list[str] | Unset = UNSET
        if not isinstance(self.eval_splits, Unset):
            eval_splits = self.eval_splits

        models = self.models

        approves_versions = self.approves_versions

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
            }
        )
        if eval_splits is not UNSET:
            field_dict["eval_splits"] = eval_splits
        if models is not UNSET:
            field_dict["models"] = models
        if approves_versions is not UNSET:
            field_dict["approves_versions"] = approves_versions

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name")

        eval_splits = cast(list[str], d.pop("eval_splits", UNSET))

        models = d.pop("models", UNSET)

        approves_versions = d.pop("approves_versions", UNSET)

        create_account_api_key_body = cls(
            name=name,
            eval_splits=eval_splits,
            models=models,
            approves_versions=approves_versions,
        )

        return create_account_api_key_body

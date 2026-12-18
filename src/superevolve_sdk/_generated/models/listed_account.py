from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="ListedAccount")


@_attrs_define
class ListedAccount:
    """
    Attributes:
        account_id (str):
        name (str):
        slug (str):
        type_ (str): personal: a personal account, made with its user when they signed up; they are its only member
            (inviting anyone into it is `personal_account_single_member`). team: a team account, made with `POST
            /v1/accounts`; its owners invite others. Set when the account is made, never changed.
        role (str): The user's role in it (Better Auth's; a comma-separated list for more than one), such as owner,
            admin or member
    """

    account_id: str
    name: str
    slug: str
    type_: str
    role: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        account_id = self.account_id

        name = self.name

        slug = self.slug

        type_ = self.type_

        role = self.role

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "account_id": account_id,
                "name": name,
                "slug": slug,
                "type": type_,
                "role": role,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        account_id = d.pop("account_id")

        name = d.pop("name")

        slug = d.pop("slug")

        type_ = d.pop("type")

        role = d.pop("role")

        listed_account = cls(
            account_id=account_id,
            name=name,
            slug=slug,
            type_=type_,
            role=role,
        )

        listed_account.additional_properties = d
        return listed_account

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

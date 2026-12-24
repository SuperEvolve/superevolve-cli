from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="ConnectorClientMetadataResponse200")


@_attrs_define
class ConnectorClientMetadataResponse200:
    """
    Attributes:
        client_id (str):
        client_name (str):
        client_uri (str):
        redirect_uris (list[str]):
    """

    client_id: str
    client_name: str
    client_uri: str
    redirect_uris: list[str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        client_id = self.client_id

        client_name = self.client_name

        client_uri = self.client_uri

        redirect_uris = self.redirect_uris

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "client_id": client_id,
                "client_name": client_name,
                "client_uri": client_uri,
                "redirect_uris": redirect_uris,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        client_id = d.pop("client_id")

        client_name = d.pop("client_name")

        client_uri = d.pop("client_uri")

        redirect_uris = cast(list[str], d.pop("redirect_uris"))

        connector_client_metadata_response_200 = cls(
            client_id=client_id,
            client_name=client_name,
            client_uri=client_uri,
            redirect_uris=redirect_uris,
        )

        connector_client_metadata_response_200.additional_properties = d
        return connector_client_metadata_response_200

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

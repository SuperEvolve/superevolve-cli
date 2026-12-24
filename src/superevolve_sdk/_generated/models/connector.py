from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.connector_allowed import ConnectorAllowed


T = TypeVar("T", bound="Connector")


@_attrs_define
class Connector:
    """
    Attributes:
        name (str):
        access_url (None | str): Where the member picks, at the service, what a connected account opens to the connector
            (GitHub: the repositories); null when connecting opens all of it
        status (str):
        allowed (ConnectorAllowed): What the member allowed their agent from then on, beside reading
    """

    name: str
    access_url: None | str
    status: str
    allowed: ConnectorAllowed
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        access_url: None | str
        access_url = self.access_url

        status = self.status

        allowed = self.allowed.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "access_url": access_url,
                "status": status,
                "allowed": allowed,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.connector_allowed import ConnectorAllowed

        d = dict(src_dict)
        name = d.pop("name")

        def _parse_access_url(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        access_url = _parse_access_url(d.pop("access_url"))

        status = d.pop("status")

        allowed = ConnectorAllowed.from_dict(d.pop("allowed"))

        connector = cls(
            name=name,
            access_url=access_url,
            status=status,
            allowed=allowed,
        )

        connector.additional_properties = d
        return connector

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

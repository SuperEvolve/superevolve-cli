from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.environment_catalog_environments_item import (
        EnvironmentCatalogEnvironmentsItem,
    )


T = TypeVar("T", bound="EnvironmentCatalog")


@_attrs_define
class EnvironmentCatalog:
    """
    Attributes:
        workspace_id (str):
        environments (list[EnvironmentCatalogEnvironmentsItem]):
    """

    workspace_id: str
    environments: list[EnvironmentCatalogEnvironmentsItem]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        workspace_id = self.workspace_id

        environments = []
        for environments_item_data in self.environments:
            environments_item = environments_item_data.to_dict()
            environments.append(environments_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "workspace_id": workspace_id,
                "environments": environments,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.environment_catalog_environments_item import (
            EnvironmentCatalogEnvironmentsItem,
        )

        d = dict(src_dict)
        workspace_id = d.pop("workspace_id")

        environments = []
        _environments = d.pop("environments")
        for environments_item_data in _environments:
            environments_item = EnvironmentCatalogEnvironmentsItem.from_dict(
                environments_item_data
            )

            environments.append(environments_item)

        environment_catalog = cls(
            workspace_id=workspace_id,
            environments=environments,
        )

        environment_catalog.additional_properties = d
        return environment_catalog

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

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.environment_catalog_environments_item_packages import (
        EnvironmentCatalogEnvironmentsItemPackages,
    )


T = TypeVar("T", bound="EnvironmentCatalogEnvironmentsItem")


@_attrs_define
class EnvironmentCatalogEnvironmentsItem:
    """
    Attributes:
        ref (str):
        scope (str):
        description (str):
        python (str):
        platform (str):
        packages (EnvironmentCatalogEnvironmentsItemPackages):
        drivers (list[str]):
    """

    ref: str
    scope: str
    description: str
    python: str
    platform: str
    packages: EnvironmentCatalogEnvironmentsItemPackages
    drivers: list[str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        ref = self.ref

        scope = self.scope

        description = self.description

        python = self.python

        platform = self.platform

        packages = self.packages.to_dict()

        drivers = self.drivers

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "ref": ref,
                "scope": scope,
                "description": description,
                "python": python,
                "platform": platform,
                "packages": packages,
                "drivers": drivers,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.environment_catalog_environments_item_packages import (
            EnvironmentCatalogEnvironmentsItemPackages,
        )

        d = dict(src_dict)
        ref = d.pop("ref")

        scope = d.pop("scope")

        description = d.pop("description")

        python = d.pop("python")

        platform = d.pop("platform")

        packages = EnvironmentCatalogEnvironmentsItemPackages.from_dict(
            d.pop("packages")
        )

        drivers = cast(list[str], d.pop("drivers"))

        environment_catalog_environments_item = cls(
            ref=ref,
            scope=scope,
            description=description,
            python=python,
            platform=platform,
            packages=packages,
            drivers=drivers,
        )

        environment_catalog_environments_item.additional_properties = d
        return environment_catalog_environments_item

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

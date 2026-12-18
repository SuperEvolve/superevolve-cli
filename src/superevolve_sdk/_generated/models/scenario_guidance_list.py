from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.scenario_guidance import ScenarioGuidance


T = TypeVar("T", bound="ScenarioGuidanceList")


@_attrs_define
class ScenarioGuidanceList:
    """
    Attributes:
        guidances (list[ScenarioGuidance]):
    """

    guidances: list[ScenarioGuidance]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        guidances = []
        for guidances_item_data in self.guidances:
            guidances_item = guidances_item_data.to_dict()
            guidances.append(guidances_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "guidances": guidances,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.scenario_guidance import ScenarioGuidance

        d = dict(src_dict)
        guidances = []
        _guidances = d.pop("guidances")
        for guidances_item_data in _guidances:
            guidances_item = ScenarioGuidance.from_dict(guidances_item_data)

            guidances.append(guidances_item)

        scenario_guidance_list = cls(
            guidances=guidances,
        )

        scenario_guidance_list.additional_properties = d
        return scenario_guidance_list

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

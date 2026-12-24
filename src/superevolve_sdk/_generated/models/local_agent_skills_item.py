from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.local_agent_skills_item_source import LocalAgentSkillsItemSource


T = TypeVar("T", bound="LocalAgentSkillsItem")


@_attrs_define
class LocalAgentSkillsItem:
    """
    Attributes:
        name (str):
        description (str):
        scope (str):
        source (LocalAgentSkillsItemSource | Unset): The plugin or the GitHub repository (`owner/repo`) the skill was
            installed from. Absent when it is not known.
    """

    name: str
    description: str
    scope: str
    source: LocalAgentSkillsItemSource | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        description = self.description

        scope = self.scope

        source: dict[str, Any] | Unset = UNSET
        if not isinstance(self.source, Unset):
            source = self.source.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "description": description,
                "scope": scope,
            }
        )
        if source is not UNSET:
            field_dict["source"] = source

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.local_agent_skills_item_source import LocalAgentSkillsItemSource

        d = dict(src_dict)
        name = d.pop("name")

        description = d.pop("description")

        scope = d.pop("scope")

        _source = d.pop("source", UNSET)
        source: LocalAgentSkillsItemSource | Unset
        if isinstance(_source, Unset):
            source = UNSET
        else:
            source = LocalAgentSkillsItemSource.from_dict(_source)

        local_agent_skills_item = cls(
            name=name,
            description=description,
            scope=scope,
            source=source,
        )

        local_agent_skills_item.additional_properties = d
        return local_agent_skills_item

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

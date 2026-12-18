from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.scenario_guidance import ScenarioGuidance


T = TypeVar("T", bound="SubmittedGuidance")


@_attrs_define
class SubmittedGuidance:
    """
    Attributes:
        guidance (ScenarioGuidance): Asynchronous user steering directive for a scenario's evolution loop.
        interrupted_run_id (None | str | Unset):
    """

    guidance: ScenarioGuidance
    interrupted_run_id: None | str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        guidance = self.guidance.to_dict()

        interrupted_run_id: None | str | Unset
        if isinstance(self.interrupted_run_id, Unset):
            interrupted_run_id = UNSET
        else:
            interrupted_run_id = self.interrupted_run_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "guidance": guidance,
            }
        )
        if interrupted_run_id is not UNSET:
            field_dict["interrupted_run_id"] = interrupted_run_id

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.scenario_guidance import ScenarioGuidance

        d = dict(src_dict)
        guidance = ScenarioGuidance.from_dict(d.pop("guidance"))

        def _parse_interrupted_run_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        interrupted_run_id = _parse_interrupted_run_id(
            d.pop("interrupted_run_id", UNSET)
        )

        submitted_guidance = cls(
            guidance=guidance,
            interrupted_run_id=interrupted_run_id,
        )

        submitted_guidance.additional_properties = d
        return submitted_guidance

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

from __future__ import annotations

from collections.abc import Mapping
from typing import (
    Any,
    Literal,
    Self,
    TypeVar,
    cast,
)

from attrs import define as _attrs_define

T = TypeVar("T", bound="CreateScenarioRequestActivationRule")


@_attrs_define
class CreateScenarioRequestActivationRule:
    """
    Attributes:
        mode (Literal['manual_review']):
    """

    mode: Literal["manual_review"]

    def to_dict(self) -> dict[str, Any]:
        mode = self.mode

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "mode": mode,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        mode = cast(Literal["manual_review"], d.pop("mode"))
        if mode != "manual_review":
            raise ValueError(f"mode must match const 'manual_review', got '{mode}'")

        create_scenario_request_activation_rule = cls(
            mode=mode,
        )

        return create_scenario_request_activation_rule

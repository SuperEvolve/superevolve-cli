from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="CancelEvalRunResponse200")


@_attrs_define
class CancelEvalRunResponse200:
    """
    Attributes:
        eval_run_id (str):
        cancel_requested (bool):
        state (str):
    """

    eval_run_id: str
    cancel_requested: bool
    state: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        eval_run_id = self.eval_run_id

        cancel_requested = self.cancel_requested

        state = self.state

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "eval_run_id": eval_run_id,
                "cancel_requested": cancel_requested,
                "state": state,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        eval_run_id = d.pop("eval_run_id")

        cancel_requested = d.pop("cancel_requested")

        state = d.pop("state")

        cancel_eval_run_response_200 = cls(
            eval_run_id=eval_run_id,
            cancel_requested=cancel_requested,
            state=state,
        )

        cancel_eval_run_response_200.additional_properties = d
        return cancel_eval_run_response_200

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

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.eval_trial import EvalTrial


T = TypeVar("T", bound="ListEvalRunTrialsResponse200")


@_attrs_define
class ListEvalRunTrialsResponse200:
    """
    Attributes:
        trials (list[EvalTrial]):
    """

    trials: list[EvalTrial]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        trials = []
        for trials_item_data in self.trials:
            trials_item = trials_item_data.to_dict()
            trials.append(trials_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "trials": trials,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.eval_trial import EvalTrial

        d = dict(src_dict)
        trials = []
        _trials = d.pop("trials")
        for trials_item_data in _trials:
            trials_item = EvalTrial.from_dict(trials_item_data)

            trials.append(trials_item)

        list_eval_run_trials_response_200 = cls(
            trials=trials,
        )

        list_eval_run_trials_response_200.additional_properties = d
        return list_eval_run_trials_response_200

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

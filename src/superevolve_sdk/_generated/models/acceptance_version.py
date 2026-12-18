from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="AcceptanceVersion")


@_attrs_define
class AcceptanceVersion:
    """
    Attributes:
        model (str):
        snapshot_id (str):
        evaluation_id (str): molt's evaluation of the snapshot on the acceptance split
        score (float | None): Its primary score on that split; null until both evaluations succeeded, and for good when
            it failed or was withdrawn before
    """

    model: str
    snapshot_id: str
    evaluation_id: str
    score: float | None
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        model = self.model

        snapshot_id = self.snapshot_id

        evaluation_id = self.evaluation_id

        score: float | None
        score = self.score

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "model": model,
                "snapshot_id": snapshot_id,
                "evaluation_id": evaluation_id,
                "score": score,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        model = d.pop("model")

        snapshot_id = d.pop("snapshot_id")

        evaluation_id = d.pop("evaluation_id")

        def _parse_score(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        score = _parse_score(d.pop("score"))

        acceptance_version = cls(
            model=model,
            snapshot_id=snapshot_id,
            evaluation_id=evaluation_id,
            score=score,
        )

        acceptance_version.additional_properties = d
        return acceptance_version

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

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="BenchmarkCheckMatrixRolloutMeans")


@_attrs_define
class BenchmarkCheckMatrixRolloutMeans:
    """
    Attributes:
        target (float | None):
        strong (float | None):
        weak (float | None):
    """

    target: float | None
    strong: float | None
    weak: float | None
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        target: float | None
        target = self.target

        strong: float | None
        strong = self.strong

        weak: float | None
        weak = self.weak

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "target": target,
                "strong": strong,
                "weak": weak,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)

        def _parse_target(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        target = _parse_target(d.pop("target"))

        def _parse_strong(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        strong = _parse_strong(d.pop("strong"))

        def _parse_weak(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        weak = _parse_weak(d.pop("weak"))

        benchmark_check_matrix_rollout_means = cls(
            target=target,
            strong=strong,
            weak=weak,
        )

        benchmark_check_matrix_rollout_means.additional_properties = d
        return benchmark_check_matrix_rollout_means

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

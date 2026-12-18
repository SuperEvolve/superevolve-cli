from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="AuthoringJobQualityItem")


@_attrs_define
class AuthoringJobQualityItem:
    """
    Attributes:
        revision (int):
        static (bool):
        sandbox (bool):
        rollout (bool | None):
        agent (bool | None):
        target_mean (float | None):
        strong_mean (float | None):
        weak_mean (float | None):
        review_id (None | str):
        code (None | str):
        passed (bool):
    """

    revision: int
    static: bool
    sandbox: bool
    rollout: bool | None
    agent: bool | None
    target_mean: float | None
    strong_mean: float | None
    weak_mean: float | None
    review_id: None | str
    code: None | str
    passed: bool
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        revision = self.revision

        static = self.static

        sandbox = self.sandbox

        rollout: bool | None
        rollout = self.rollout

        agent: bool | None
        agent = self.agent

        target_mean: float | None
        target_mean = self.target_mean

        strong_mean: float | None
        strong_mean = self.strong_mean

        weak_mean: float | None
        weak_mean = self.weak_mean

        review_id: None | str
        review_id = self.review_id

        code: None | str
        code = self.code

        passed = self.passed

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "revision": revision,
                "static": static,
                "sandbox": sandbox,
                "rollout": rollout,
                "agent": agent,
                "target_mean": target_mean,
                "strong_mean": strong_mean,
                "weak_mean": weak_mean,
                "review_id": review_id,
                "code": code,
                "passed": passed,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        revision = d.pop("revision")

        static = d.pop("static")

        sandbox = d.pop("sandbox")

        def _parse_rollout(data: object) -> bool | None:
            if data is None:
                return data
            return cast(bool | None, data)

        rollout = _parse_rollout(d.pop("rollout"))

        def _parse_agent(data: object) -> bool | None:
            if data is None:
                return data
            return cast(bool | None, data)

        agent = _parse_agent(d.pop("agent"))

        def _parse_target_mean(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        target_mean = _parse_target_mean(d.pop("target_mean"))

        def _parse_strong_mean(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        strong_mean = _parse_strong_mean(d.pop("strong_mean"))

        def _parse_weak_mean(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        weak_mean = _parse_weak_mean(d.pop("weak_mean"))

        def _parse_review_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        review_id = _parse_review_id(d.pop("review_id"))

        def _parse_code(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        code = _parse_code(d.pop("code"))

        passed = d.pop("passed")

        authoring_job_quality_item = cls(
            revision=revision,
            static=static,
            sandbox=sandbox,
            rollout=rollout,
            agent=agent,
            target_mean=target_mean,
            strong_mean=strong_mean,
            weak_mean=weak_mean,
            review_id=review_id,
            code=code,
            passed=passed,
        )

        authoring_job_quality_item.additional_properties = d
        return authoring_job_quality_item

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

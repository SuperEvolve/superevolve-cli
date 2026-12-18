from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="AuthoringReviewTask")


@_attrs_define
class AuthoringReviewTask:
    """
    Attributes:
        task_id (str):
        sha256 (str):
        state (str):
        strong_score (float | None):
        weak_score (float | None):
        target_score (float | None): The job's target agent, when it names one
        flags (list[str]):
        suggestions (list[str]):
        reason (None | str):
        code (None | str):
        reused (bool):
    """

    task_id: str
    sha256: str
    state: str
    strong_score: float | None
    weak_score: float | None
    target_score: float | None
    flags: list[str]
    suggestions: list[str]
    reason: None | str
    code: None | str
    reused: bool
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        task_id = self.task_id

        sha256 = self.sha256

        state = self.state

        strong_score: float | None
        strong_score = self.strong_score

        weak_score: float | None
        weak_score = self.weak_score

        target_score: float | None
        target_score = self.target_score

        flags = self.flags

        suggestions = self.suggestions

        reason: None | str
        reason = self.reason

        code: None | str
        code = self.code

        reused = self.reused

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "task_id": task_id,
                "sha256": sha256,
                "state": state,
                "strong_score": strong_score,
                "weak_score": weak_score,
                "target_score": target_score,
                "flags": flags,
                "suggestions": suggestions,
                "reason": reason,
                "code": code,
                "reused": reused,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        task_id = d.pop("task_id")

        sha256 = d.pop("sha256")

        state = d.pop("state")

        def _parse_strong_score(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        strong_score = _parse_strong_score(d.pop("strong_score"))

        def _parse_weak_score(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        weak_score = _parse_weak_score(d.pop("weak_score"))

        def _parse_target_score(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        target_score = _parse_target_score(d.pop("target_score"))

        flags = cast(list[str], d.pop("flags"))

        suggestions = cast(list[str], d.pop("suggestions"))

        def _parse_reason(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        reason = _parse_reason(d.pop("reason"))

        def _parse_code(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        code = _parse_code(d.pop("code"))

        reused = d.pop("reused")

        authoring_review_task = cls(
            task_id=task_id,
            sha256=sha256,
            state=state,
            strong_score=strong_score,
            weak_score=weak_score,
            target_score=target_score,
            flags=flags,
            suggestions=suggestions,
            reason=reason,
            code=code,
            reused=reused,
        )

        authoring_review_task.additional_properties = d
        return authoring_review_task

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

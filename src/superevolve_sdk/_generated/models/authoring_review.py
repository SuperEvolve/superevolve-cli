from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.authoring_review_task import AuthoringReviewTask


T = TypeVar("T", bound="AuthoringReview")


@_attrs_define
class AuthoringReview:
    """
    Attributes:
        job_id (str):
        review_id (str):
        revision (int):
        auto (bool): Started by the job's quality loop rather than a member
        state (str):
        stale (bool):
        code (None | str):
        tasks (list[AuthoringReviewTask]):
    """

    job_id: str
    review_id: str
    revision: int
    auto: bool
    state: str
    stale: bool
    code: None | str
    tasks: list[AuthoringReviewTask]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        job_id = self.job_id

        review_id = self.review_id

        revision = self.revision

        auto = self.auto

        state = self.state

        stale = self.stale

        code: None | str
        code = self.code

        tasks = []
        for tasks_item_data in self.tasks:
            tasks_item = tasks_item_data.to_dict()
            tasks.append(tasks_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "job_id": job_id,
                "review_id": review_id,
                "revision": revision,
                "auto": auto,
                "state": state,
                "stale": stale,
                "code": code,
                "tasks": tasks,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.authoring_review_task import AuthoringReviewTask

        d = dict(src_dict)
        job_id = d.pop("job_id")

        review_id = d.pop("review_id")

        revision = d.pop("revision")

        auto = d.pop("auto")

        state = d.pop("state")

        stale = d.pop("stale")

        def _parse_code(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        code = _parse_code(d.pop("code"))

        tasks = []
        _tasks = d.pop("tasks")
        for tasks_item_data in _tasks:
            tasks_item = AuthoringReviewTask.from_dict(tasks_item_data)

            tasks.append(tasks_item)

        authoring_review = cls(
            job_id=job_id,
            review_id=review_id,
            revision=revision,
            auto=auto,
            state=state,
            stale=stale,
            code=code,
            tasks=tasks,
        )

        authoring_review.additional_properties = d
        return authoring_review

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

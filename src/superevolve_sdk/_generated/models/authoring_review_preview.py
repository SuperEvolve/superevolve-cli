from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="AuthoringReviewPreview")


@_attrs_define
class AuthoringReviewPreview:
    """
    Attributes:
        job_id (str):
        revision (int):
        task_count (int):
        review_id (None | str): Most recent review identifier, or null for an unreviewed job.
        new_trials (int):
        checker_batches (int):
        plan_digest (str): Names exactly what this estimate covers; a review started with it runs that plan or nothing
            (`review_plan_changed`).
    """

    job_id: str
    revision: int
    task_count: int
    review_id: None | str
    new_trials: int
    checker_batches: int
    plan_digest: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        job_id = self.job_id

        revision = self.revision

        task_count = self.task_count

        review_id: None | str
        review_id = self.review_id

        new_trials = self.new_trials

        checker_batches = self.checker_batches

        plan_digest = self.plan_digest

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "job_id": job_id,
                "revision": revision,
                "task_count": task_count,
                "review_id": review_id,
                "new_trials": new_trials,
                "checker_batches": checker_batches,
                "plan_digest": plan_digest,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        job_id = d.pop("job_id")

        revision = d.pop("revision")

        task_count = d.pop("task_count")

        def _parse_review_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        review_id = _parse_review_id(d.pop("review_id"))

        new_trials = d.pop("new_trials")

        checker_batches = d.pop("checker_batches")

        plan_digest = d.pop("plan_digest")

        authoring_review_preview = cls(
            job_id=job_id,
            revision=revision,
            task_count=task_count,
            review_id=review_id,
            new_trials=new_trials,
            checker_batches=checker_batches,
            plan_digest=plan_digest,
        )

        authoring_review_preview.additional_properties = d
        return authoring_review_preview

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

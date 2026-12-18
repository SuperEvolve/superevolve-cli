from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

T = TypeVar("T", bound="StartAuthoringReview")


@_attrs_define
class StartAuthoringReview:
    """
    Attributes:
        request_id (str):
        plan_digest (str): The `plan_digest` of the preview the caller agreed to.
    """

    request_id: str
    plan_digest: str

    def to_dict(self) -> dict[str, Any]:
        request_id = self.request_id

        plan_digest = self.plan_digest

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "request_id": request_id,
                "plan_digest": plan_digest,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        request_id = d.pop("request_id")

        plan_digest = d.pop("plan_digest")

        start_authoring_review = cls(
            request_id=request_id,
            plan_digest=plan_digest,
        )

        return start_authoring_review

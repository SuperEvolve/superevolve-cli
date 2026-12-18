from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="PlazaSubmissionReview")


@_attrs_define
class PlazaSubmissionReview:
    """
    Attributes:
        review_id (str):
        pr_number (int):
        agent_name (str):
        reviewer_id (str):
        reviewer_label (str):
        decision (str):
        comment (str):
        github_comment_url (str):
        created_at (datetime.datetime):
        updated_at (datetime.datetime):
    """

    review_id: str
    pr_number: int
    agent_name: str
    reviewer_id: str
    reviewer_label: str
    decision: str
    comment: str
    github_comment_url: str
    created_at: datetime.datetime
    updated_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        review_id = self.review_id

        pr_number = self.pr_number

        agent_name = self.agent_name

        reviewer_id = self.reviewer_id

        reviewer_label = self.reviewer_label

        decision = self.decision

        comment = self.comment

        github_comment_url = self.github_comment_url

        created_at = self.created_at.isoformat()

        updated_at = self.updated_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "review_id": review_id,
                "pr_number": pr_number,
                "agent_name": agent_name,
                "reviewer_id": reviewer_id,
                "reviewer_label": reviewer_label,
                "decision": decision,
                "comment": comment,
                "github_comment_url": github_comment_url,
                "created_at": created_at,
                "updated_at": updated_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        review_id = d.pop("review_id")

        pr_number = d.pop("pr_number")

        agent_name = d.pop("agent_name")

        reviewer_id = d.pop("reviewer_id")

        reviewer_label = d.pop("reviewer_label")

        decision = d.pop("decision")

        comment = d.pop("comment")

        github_comment_url = d.pop("github_comment_url")

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        updated_at = datetime.datetime.fromisoformat(d.pop("updated_at"))

        plaza_submission_review = cls(
            review_id=review_id,
            pr_number=pr_number,
            agent_name=agent_name,
            reviewer_id=reviewer_id,
            reviewer_label=reviewer_label,
            decision=decision,
            comment=comment,
            github_comment_url=github_comment_url,
            created_at=created_at,
            updated_at=updated_at,
        )

        plaza_submission_review.additional_properties = d
        return plaza_submission_review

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

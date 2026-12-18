from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="AuthoringReviewSelection")


@_attrs_define
class AuthoringReviewSelection:
    """
    Attributes:
        task_ids (list[str]):
        comment (None | str | Unset):
    """

    task_ids: list[str]
    comment: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        task_ids = self.task_ids

        comment: None | str | Unset
        if isinstance(self.comment, Unset):
            comment = UNSET
        else:
            comment = self.comment

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "task_ids": task_ids,
            }
        )
        if comment is not UNSET:
            field_dict["comment"] = comment

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        task_ids = cast(list[str], d.pop("task_ids"))

        def _parse_comment(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        comment = _parse_comment(d.pop("comment", UNSET))

        authoring_review_selection = cls(
            task_ids=task_ids,
            comment=comment,
        )

        return authoring_review_selection

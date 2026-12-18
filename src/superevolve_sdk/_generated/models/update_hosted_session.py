from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="UpdateHostedSession")


@_attrs_define
class UpdateHostedSession:
    """What to change of the session; a body naming none of these is `invalid_request`.

    Attributes:
        title (str | Unset): The session's new title. Kept on one line: each run of spaces and line breaks becomes one
            space, none at either end; then 1 to 120 characters (code points).
        archived (bool | Unset): true archives the session, false takes it out of the archive.
        deleted (bool | Unset): true deletes the session, false brings a deleted one back as it was.
    """

    title: str | Unset = UNSET
    archived: bool | Unset = UNSET
    deleted: bool | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        title = self.title

        archived = self.archived

        deleted = self.deleted

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if title is not UNSET:
            field_dict["title"] = title
        if archived is not UNSET:
            field_dict["archived"] = archived
        if deleted is not UNSET:
            field_dict["deleted"] = deleted

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        title = d.pop("title", UNSET)

        archived = d.pop("archived", UNSET)

        deleted = d.pop("deleted", UNSET)

        update_hosted_session = cls(
            title=title,
            archived=archived,
            deleted=deleted,
        )

        return update_hosted_session

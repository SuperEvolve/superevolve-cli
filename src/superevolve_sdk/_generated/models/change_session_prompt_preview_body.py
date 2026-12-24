from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define

from ..models.change_session_prompt_preview_body_action import (
    ChangeSessionPromptPreviewBodyAction,
)
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.change_session_prompt_preview_body_files import (
        ChangeSessionPromptPreviewBodyFiles,
    )


T = TypeVar("T", bound="ChangeSessionPromptPreviewBody")


@_attrs_define
class ChangeSessionPromptPreviewBody:
    """Deploy requires branch, commit, follow and the hosted prompt only. Other actions take only action and revision.

    Attributes:
        revision (None | str):
        action (ChangeSessionPromptPreviewBodyAction):
        branch (str | Unset):
        commit (str | Unset):
        follow (bool | Unset):
        files (ChangeSessionPromptPreviewBodyFiles | Unset):
    """

    revision: None | str
    action: ChangeSessionPromptPreviewBodyAction
    branch: str | Unset = UNSET
    commit: str | Unset = UNSET
    follow: bool | Unset = UNSET
    files: ChangeSessionPromptPreviewBodyFiles | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        revision: None | str
        revision = self.revision

        action = self.action.value

        branch = self.branch

        commit = self.commit

        follow = self.follow

        files: dict[str, Any] | Unset = UNSET
        if not isinstance(self.files, Unset):
            files = self.files.to_dict()

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "revision": revision,
                "action": action,
            }
        )
        if branch is not UNSET:
            field_dict["branch"] = branch
        if commit is not UNSET:
            field_dict["commit"] = commit
        if follow is not UNSET:
            field_dict["follow"] = follow
        if files is not UNSET:
            field_dict["files"] = files

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.change_session_prompt_preview_body_files import (
            ChangeSessionPromptPreviewBodyFiles,
        )

        d = dict(src_dict)

        def _parse_revision(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        revision = _parse_revision(d.pop("revision"))

        action = ChangeSessionPromptPreviewBodyAction(d.pop("action"))

        branch = d.pop("branch", UNSET)

        commit = d.pop("commit", UNSET)

        follow = d.pop("follow", UNSET)

        _files = d.pop("files", UNSET)
        files: ChangeSessionPromptPreviewBodyFiles | Unset
        if isinstance(_files, Unset):
            files = UNSET
        else:
            files = ChangeSessionPromptPreviewBodyFiles.from_dict(_files)

        change_session_prompt_preview_body = cls(
            revision=revision,
            action=action,
            branch=branch,
            commit=commit,
            follow=follow,
            files=files,
        )

        return change_session_prompt_preview_body

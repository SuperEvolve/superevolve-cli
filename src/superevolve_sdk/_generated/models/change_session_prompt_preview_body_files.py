from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

T = TypeVar("T", bound="ChangeSessionPromptPreviewBodyFiles")


@_attrs_define
class ChangeSessionPromptPreviewBodyFiles:
    """
    Attributes:
        hostedflame_agents_md (str):
    """

    hostedflame_agents_md: str

    def to_dict(self) -> dict[str, Any]:
        hostedflame_agents_md = self.hostedflame_agents_md

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "hosted/flame/AGENTS.md": hostedflame_agents_md,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        hostedflame_agents_md = d.pop("hosted/flame/AGENTS.md")

        change_session_prompt_preview_body_files = cls(
            hostedflame_agents_md=hostedflame_agents_md,
        )

        return change_session_prompt_preview_body_files

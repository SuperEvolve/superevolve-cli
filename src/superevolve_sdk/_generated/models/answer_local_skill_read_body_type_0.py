from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.answer_local_skill_read_body_type_0_state import (
    AnswerLocalSkillReadBodyType0State,
)

T = TypeVar("T", bound="AnswerLocalSkillReadBodyType0")


@_attrs_define
class AnswerLocalSkillReadBodyType0:
    """
    Attributes:
        state (AnswerLocalSkillReadBodyType0State):
        text (str): The skill's SKILL.md.
        truncated (bool): Whether the file is longer than what is sent.
    """

    state: AnswerLocalSkillReadBodyType0State
    text: str
    truncated: bool

    def to_dict(self) -> dict[str, Any]:
        state = self.state.value

        text = self.text

        truncated = self.truncated

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "state": state,
                "text": text,
                "truncated": truncated,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        state = AnswerLocalSkillReadBodyType0State(d.pop("state"))

        text = d.pop("text")

        truncated = d.pop("truncated")

        answer_local_skill_read_body_type_0 = cls(
            state=state,
            text=text,
            truncated=truncated,
        )

        return answer_local_skill_read_body_type_0

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.answer_local_skill_read_body_type_1_state import (
    AnswerLocalSkillReadBodyType1State,
)

T = TypeVar("T", bound="AnswerLocalSkillReadBodyType1")


@_attrs_define
class AnswerLocalSkillReadBodyType1:
    """
    Attributes:
        state (AnswerLocalSkillReadBodyType1State): The computer has no such skill any more or cannot read it.
    """

    state: AnswerLocalSkillReadBodyType1State

    def to_dict(self) -> dict[str, Any]:
        state = self.state.value

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "state": state,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        state = AnswerLocalSkillReadBodyType1State(d.pop("state"))

        answer_local_skill_read_body_type_1 = cls(
            state=state,
        )

        return answer_local_skill_read_body_type_1

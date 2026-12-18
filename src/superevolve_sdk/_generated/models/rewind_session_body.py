from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

T = TypeVar("T", bound="RewindSessionBody")


@_attrs_define
class RewindSessionBody:
    """
    Attributes:
        from_turn (int): The first turn replaced
    """

    from_turn: int

    def to_dict(self) -> dict[str, Any]:
        from_turn = self.from_turn

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "from_turn": from_turn,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        from_turn = d.pop("from_turn")

        rewind_session_body = cls(
            from_turn=from_turn,
        )

        return rewind_session_body

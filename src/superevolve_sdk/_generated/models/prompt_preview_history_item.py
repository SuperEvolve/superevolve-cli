from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.prompt_source import PromptSource


T = TypeVar("T", bound="PromptPreviewHistoryItem")


@_attrs_define
class PromptPreviewHistoryItem:
    """
    Attributes:
        turn (int):
        problem (None | str):
        loaded (None | PromptSource):
    """

    turn: int
    problem: None | str
    loaded: None | PromptSource
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.prompt_source import PromptSource

        turn = self.turn

        problem: None | str
        problem = self.problem

        loaded: dict[str, Any] | None
        if isinstance(self.loaded, PromptSource):
            loaded = self.loaded.to_dict()
        else:
            loaded = self.loaded

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "turn": turn,
                "problem": problem,
                "loaded": loaded,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.prompt_source import PromptSource

        d = dict(src_dict)
        turn = d.pop("turn")

        def _parse_problem(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        problem = _parse_problem(d.pop("problem"))

        def _parse_loaded(data: object) -> None | PromptSource:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                loaded_type_0 = PromptSource.from_dict(data)

                return loaded_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | PromptSource, data)

        loaded = _parse_loaded(d.pop("loaded"))

        prompt_preview_history_item = cls(
            turn=turn,
            problem=problem,
            loaded=loaded,
        )

        prompt_preview_history_item.additional_properties = d
        return prompt_preview_history_item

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

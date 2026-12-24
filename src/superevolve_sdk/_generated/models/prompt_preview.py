from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.prompt_preview_history_item import PromptPreviewHistoryItem
    from ..models.prompt_preview_next_runtime_type_0 import (
        PromptPreviewNextRuntimeType0,
    )
    from ..models.prompt_source import PromptSource


T = TypeVar("T", bound="PromptPreview")


@_attrs_define
class PromptPreview:
    """
    Attributes:
        revision (None | str):
        following (bool):
        selected (None | PromptSource):
        previous (None | PromptSource):
        history (list[PromptPreviewHistoryItem]):
        next_prompt (PromptSource | Unset):
        next_runtime (None | PromptPreviewNextRuntimeType0 | Unset):
    """

    revision: None | str
    following: bool
    selected: None | PromptSource
    previous: None | PromptSource
    history: list[PromptPreviewHistoryItem]
    next_prompt: PromptSource | Unset = UNSET
    next_runtime: None | PromptPreviewNextRuntimeType0 | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.prompt_preview_next_runtime_type_0 import (
            PromptPreviewNextRuntimeType0,
        )
        from ..models.prompt_source import PromptSource

        revision: None | str
        revision = self.revision

        following = self.following

        selected: dict[str, Any] | None
        if isinstance(self.selected, PromptSource):
            selected = self.selected.to_dict()
        else:
            selected = self.selected

        previous: dict[str, Any] | None
        if isinstance(self.previous, PromptSource):
            previous = self.previous.to_dict()
        else:
            previous = self.previous

        history = []
        for history_item_data in self.history:
            history_item = history_item_data.to_dict()
            history.append(history_item)

        next_prompt: dict[str, Any] | Unset = UNSET
        if not isinstance(self.next_prompt, Unset):
            next_prompt = self.next_prompt.to_dict()

        next_runtime: dict[str, Any] | None | Unset
        if isinstance(self.next_runtime, Unset):
            next_runtime = UNSET
        elif isinstance(self.next_runtime, PromptPreviewNextRuntimeType0):
            next_runtime = self.next_runtime.to_dict()
        else:
            next_runtime = self.next_runtime

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "revision": revision,
                "following": following,
                "selected": selected,
                "previous": previous,
                "history": history,
            }
        )
        if next_prompt is not UNSET:
            field_dict["nextPrompt"] = next_prompt
        if next_runtime is not UNSET:
            field_dict["nextRuntime"] = next_runtime

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.prompt_preview_history_item import PromptPreviewHistoryItem
        from ..models.prompt_preview_next_runtime_type_0 import (
            PromptPreviewNextRuntimeType0,
        )
        from ..models.prompt_source import PromptSource

        d = dict(src_dict)

        def _parse_revision(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        revision = _parse_revision(d.pop("revision"))

        following = d.pop("following")

        def _parse_selected(data: object) -> None | PromptSource:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                selected_type_0 = PromptSource.from_dict(data)

                return selected_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | PromptSource, data)

        selected = _parse_selected(d.pop("selected"))

        def _parse_previous(data: object) -> None | PromptSource:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                previous_type_0 = PromptSource.from_dict(data)

                return previous_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | PromptSource, data)

        previous = _parse_previous(d.pop("previous"))

        history = []
        _history = d.pop("history")
        for history_item_data in _history:
            history_item = PromptPreviewHistoryItem.from_dict(history_item_data)

            history.append(history_item)

        _next_prompt = d.pop("nextPrompt", UNSET)
        next_prompt: PromptSource | Unset
        if isinstance(_next_prompt, Unset):
            next_prompt = UNSET
        else:
            next_prompt = PromptSource.from_dict(_next_prompt)

        def _parse_next_runtime(
            data: object,
        ) -> None | PromptPreviewNextRuntimeType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                next_runtime_type_0 = PromptPreviewNextRuntimeType0.from_dict(data)

                return next_runtime_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | PromptPreviewNextRuntimeType0 | Unset, data)

        next_runtime = _parse_next_runtime(d.pop("nextRuntime", UNSET))

        prompt_preview = cls(
            revision=revision,
            following=following,
            selected=selected,
            previous=previous,
            history=history,
            next_prompt=next_prompt,
            next_runtime=next_runtime,
        )

        prompt_preview.additional_properties = d
        return prompt_preview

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

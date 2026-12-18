from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="DiffLine")


@_attrs_define
class DiffLine:
    """
    Attributes:
        kind (str):
        old_line (int | None):
        new_line (int | None):
        text (str):
    """

    kind: str
    old_line: int | None
    new_line: int | None
    text: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        kind = self.kind

        old_line: int | None
        old_line = self.old_line

        new_line: int | None
        new_line = self.new_line

        text = self.text

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "kind": kind,
                "old_line": old_line,
                "new_line": new_line,
                "text": text,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        kind = d.pop("kind")

        def _parse_old_line(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        old_line = _parse_old_line(d.pop("old_line"))

        def _parse_new_line(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        new_line = _parse_new_line(d.pop("new_line"))

        text = d.pop("text")

        diff_line = cls(
            kind=kind,
            old_line=old_line,
            new_line=new_line,
            text=text,
        )

        diff_line.additional_properties = d
        return diff_line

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

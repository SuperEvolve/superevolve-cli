from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="MaterialAttachment")


@_attrs_define
class MaterialAttachment:
    """
    Attributes:
        material_id (str):
        filename (None | str | Unset):
    """

    material_id: str
    filename: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        material_id = self.material_id

        filename: None | str | Unset
        if isinstance(self.filename, Unset):
            filename = UNSET
        else:
            filename = self.filename

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "material_id": material_id,
            }
        )
        if filename is not UNSET:
            field_dict["filename"] = filename

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        material_id = d.pop("material_id")

        def _parse_filename(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        filename = _parse_filename(d.pop("filename", UNSET))

        material_attachment = cls(
            material_id=material_id,
            filename=filename,
        )

        return material_attachment

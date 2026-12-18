from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

T = TypeVar("T", bound="AdapterSpec")


@_attrs_define
class AdapterSpec:
    """
    Attributes:
        entrypoint (str): Path within the bundle to a JavaScript or Python ACP server, executed only inside a trial.
    """

    entrypoint: str

    def to_dict(self) -> dict[str, Any]:
        entrypoint = self.entrypoint

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "entrypoint": entrypoint,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        entrypoint = d.pop("entrypoint")

        adapter_spec = cls(
            entrypoint=entrypoint,
        )

        return adapter_spec

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="SessionImport")


@_attrs_define
class SessionImport:
    """
    Attributes:
        path (str): The import's main file, relative to the conversation's directory (`imports/<directory>/<file>`, the
            ATIF `trajectory.json` or the text as replaced); what a prompt's resource link names (`uri`).
        size (int): The size in bytes of the file as sent.
        sha256 (str): The sha256 of the file as sent.
        source (str): What the sandbox took it for.
        status (str): `written`: converted to ATIF; `degraded`: converted, some lines left out; `unconverted`: kept as
            text.
        steps (int | None): The trajectory's steps once converted; null for text.
        rechecked (int): How many more values the sandbox's check replaced, beyond what the browser had.
    """

    path: str
    size: int
    sha256: str
    source: str
    status: str
    steps: int | None
    rechecked: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        path = self.path

        size = self.size

        sha256 = self.sha256

        source = self.source

        status = self.status

        steps: int | None
        steps = self.steps

        rechecked = self.rechecked

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "path": path,
                "size": size,
                "sha256": sha256,
                "source": source,
                "status": status,
                "steps": steps,
                "rechecked": rechecked,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        path = d.pop("path")

        size = d.pop("size")

        sha256 = d.pop("sha256")

        source = d.pop("source")

        status = d.pop("status")

        def _parse_steps(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        steps = _parse_steps(d.pop("steps"))

        rechecked = d.pop("rechecked")

        session_import = cls(
            path=path,
            size=size,
            sha256=sha256,
            source=source,
            status=status,
            steps=steps,
            rechecked=rechecked,
        )

        session_import.additional_properties = d
        return session_import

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

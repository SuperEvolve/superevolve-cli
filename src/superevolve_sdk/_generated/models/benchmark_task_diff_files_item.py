from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="BenchmarkTaskDiffFilesItem")


@_attrs_define
class BenchmarkTaskDiffFilesItem:
    """
    Attributes:
        path (str):
        change (str):
        from_sha256 (None | str):
        to_sha256 (None | str):
        from_executable (bool | None):
        to_executable (bool | None):
    """

    path: str
    change: str
    from_sha256: None | str
    to_sha256: None | str
    from_executable: bool | None
    to_executable: bool | None
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        path = self.path

        change = self.change

        from_sha256: None | str
        from_sha256 = self.from_sha256

        to_sha256: None | str
        to_sha256 = self.to_sha256

        from_executable: bool | None
        from_executable = self.from_executable

        to_executable: bool | None
        to_executable = self.to_executable

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "path": path,
                "change": change,
                "from_sha256": from_sha256,
                "to_sha256": to_sha256,
                "from_executable": from_executable,
                "to_executable": to_executable,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        path = d.pop("path")

        change = d.pop("change")

        def _parse_from_sha256(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        from_sha256 = _parse_from_sha256(d.pop("from_sha256"))

        def _parse_to_sha256(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        to_sha256 = _parse_to_sha256(d.pop("to_sha256"))

        def _parse_from_executable(data: object) -> bool | None:
            if data is None:
                return data
            return cast(bool | None, data)

        from_executable = _parse_from_executable(d.pop("from_executable"))

        def _parse_to_executable(data: object) -> bool | None:
            if data is None:
                return data
            return cast(bool | None, data)

        to_executable = _parse_to_executable(d.pop("to_executable"))

        benchmark_task_diff_files_item = cls(
            path=path,
            change=change,
            from_sha256=from_sha256,
            to_sha256=to_sha256,
            from_executable=from_executable,
            to_executable=to_executable,
        )

        benchmark_task_diff_files_item.additional_properties = d
        return benchmark_task_diff_files_item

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

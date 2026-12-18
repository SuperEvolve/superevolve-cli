from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="StartEvalRunRequestBenchmark")


@_attrs_define
class StartEvalRunRequestBenchmark:
    """
    Attributes:
        name (str): A benchmark's name, or one version's id (a `version_id` of `listBenchmarks`), which names that
            version of the account's own datasets or a preset for good, whatever is published after; another account's id is
            not found (`benchmark_not_found`).
        version (int | None | str | Unset): The latest when absent; not taken when `name` is a version id
            (`invalid_request`).
        split (str | Unset): Required when the version has more than one split.
    """

    name: str
    version: int | None | str | Unset = UNSET
    split: str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        version: int | None | str | Unset
        if isinstance(self.version, Unset):
            version = UNSET
        else:
            version = self.version

        split = self.split

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
            }
        )
        if version is not UNSET:
            field_dict["version"] = version
        if split is not UNSET:
            field_dict["split"] = split

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name")

        def _parse_version(data: object) -> int | None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | str | Unset, data)

        version = _parse_version(d.pop("version", UNSET))

        split = d.pop("split", UNSET)

        start_eval_run_request_benchmark = cls(
            name=name,
            version=version,
            split=split,
        )

        return start_eval_run_request_benchmark

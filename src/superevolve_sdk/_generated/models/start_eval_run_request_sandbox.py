from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="StartEvalRunRequestSandbox")


@_attrs_define
class StartEvalRunRequestSandbox:
    """
    Attributes:
        runtime (None | str | Unset): A runtime of GET /v1/runtimes (`dsh@<version>` is `dsh-<version>`); else the
            dataset's, else `default`.
    """

    runtime: None | str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        runtime: None | str | Unset
        if isinstance(self.runtime, Unset):
            runtime = UNSET
        else:
            runtime = self.runtime

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if runtime is not UNSET:
            field_dict["runtime"] = runtime

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)

        def _parse_runtime(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        runtime = _parse_runtime(d.pop("runtime", UNSET))

        start_eval_run_request_sandbox = cls(
            runtime=runtime,
        )

        return start_eval_run_request_sandbox

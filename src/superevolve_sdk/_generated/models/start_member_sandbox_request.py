from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="StartMemberSandboxRequest")


@_attrs_define
class StartMemberSandboxRequest:
    """
    Attributes:
        runtime (str | Unset): One of the deployment's runtimes (the names `GET /v1/runtimes` lists); its default when
            left out
    """

    runtime: str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        runtime = self.runtime

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if runtime is not UNSET:
            field_dict["runtime"] = runtime

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        runtime = d.pop("runtime", UNSET)

        start_member_sandbox_request = cls(
            runtime=runtime,
        )

        return start_member_sandbox_request

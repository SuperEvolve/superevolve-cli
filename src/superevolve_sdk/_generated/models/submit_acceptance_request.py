from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="SubmitAcceptanceRequest")


@_attrs_define
class SubmitAcceptanceRequest:
    """
    Attributes:
        snapshot_id (str | Unset): The candidate; molt's head when left out
    """

    snapshot_id: str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        snapshot_id = self.snapshot_id

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if snapshot_id is not UNSET:
            field_dict["snapshot_id"] = snapshot_id

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        snapshot_id = d.pop("snapshot_id", UNSET)

        submit_acceptance_request = cls(
            snapshot_id=snapshot_id,
        )

        return submit_acceptance_request

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.submit_guidance_request_scope import SubmitGuidanceRequestScope
from ..types import UNSET, Unset

T = TypeVar("T", bound="SubmitGuidanceRequest")


@_attrs_define
class SubmitGuidanceRequest:
    """
    Attributes:
        message (str):
        anchor_node_id (str | Unset):
        scope (SubmitGuidanceRequestScope | Unset):
        interrupt (bool | Unset):
    """

    message: str
    anchor_node_id: str | Unset = UNSET
    scope: SubmitGuidanceRequestScope | Unset = UNSET
    interrupt: bool | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        message = self.message

        anchor_node_id = self.anchor_node_id

        scope: str | Unset = UNSET
        if not isinstance(self.scope, Unset):
            scope = self.scope.value

        interrupt = self.interrupt

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "message": message,
            }
        )
        if anchor_node_id is not UNSET:
            field_dict["anchor_node_id"] = anchor_node_id
        if scope is not UNSET:
            field_dict["scope"] = scope
        if interrupt is not UNSET:
            field_dict["interrupt"] = interrupt

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        message = d.pop("message")

        anchor_node_id = d.pop("anchor_node_id", UNSET)

        _scope = d.pop("scope", UNSET)
        scope: SubmitGuidanceRequestScope | Unset
        if isinstance(_scope, Unset):
            scope = UNSET
        else:
            scope = SubmitGuidanceRequestScope(_scope)

        interrupt = d.pop("interrupt", UNSET)

        submit_guidance_request = cls(
            message=message,
            anchor_node_id=anchor_node_id,
            scope=scope,
            interrupt=interrupt,
        )

        return submit_guidance_request

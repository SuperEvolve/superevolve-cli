from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define

if TYPE_CHECKING:
    from ..models.tool_request_input import ToolRequestInput


T = TypeVar("T", bound="ToolRequest")


@_attrs_define
class ToolRequest:
    """
    Attributes:
        input_ (ToolRequestInput): Values matching this tool's input_schema.
        purpose (str):
        idempotency_key (str):
    """

    input_: ToolRequestInput
    purpose: str
    idempotency_key: str

    def to_dict(self) -> dict[str, Any]:
        input_ = self.input_.to_dict()

        purpose = self.purpose

        idempotency_key = self.idempotency_key

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "input": input_,
                "purpose": purpose,
                "idempotency_key": idempotency_key,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.tool_request_input import ToolRequestInput

        d = dict(src_dict)
        input_ = ToolRequestInput.from_dict(d.pop("input"))

        purpose = d.pop("purpose")

        idempotency_key = d.pop("idempotency_key")

        tool_request = cls(
            input_=input_,
            purpose=purpose,
            idempotency_key=idempotency_key,
        )

        return tool_request

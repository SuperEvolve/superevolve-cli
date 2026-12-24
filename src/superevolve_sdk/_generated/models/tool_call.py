from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.tool_result import ToolResult


T = TypeVar("T", bound="ToolCall")


@_attrs_define
class ToolCall:
    """
    Attributes:
        call_id (str):
        workspace_id (str):
        state (str):
        charged_micro_credits (int | None):
        error_code (None | str):
        result (None | ToolResult):
        error_message (str | Unset): What went wrong, in the supplier's or the service's words. Present when a
            supplier's tool brought no result.
        next_ (str | Unset): What an agent should do now. Present with error_message.
    """

    call_id: str
    workspace_id: str
    state: str
    charged_micro_credits: int | None
    error_code: None | str
    result: None | ToolResult
    error_message: str | Unset = UNSET
    next_: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.tool_result import ToolResult

        call_id = self.call_id

        workspace_id = self.workspace_id

        state = self.state

        charged_micro_credits: int | None
        charged_micro_credits = self.charged_micro_credits

        error_code: None | str
        error_code = self.error_code

        result: dict[str, Any] | None
        if isinstance(self.result, ToolResult):
            result = self.result.to_dict()
        else:
            result = self.result

        error_message = self.error_message

        next_ = self.next_

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "call_id": call_id,
                "workspace_id": workspace_id,
                "state": state,
                "charged_micro_credits": charged_micro_credits,
                "error_code": error_code,
                "result": result,
            }
        )
        if error_message is not UNSET:
            field_dict["error_message"] = error_message
        if next_ is not UNSET:
            field_dict["next"] = next_

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.tool_result import ToolResult

        d = dict(src_dict)
        call_id = d.pop("call_id")

        workspace_id = d.pop("workspace_id")

        state = d.pop("state")

        def _parse_charged_micro_credits(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        charged_micro_credits = _parse_charged_micro_credits(
            d.pop("charged_micro_credits")
        )

        def _parse_error_code(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        error_code = _parse_error_code(d.pop("error_code"))

        def _parse_result(data: object) -> None | ToolResult:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                result_type_0 = ToolResult.from_dict(data)

                return result_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | ToolResult, data)

        result = _parse_result(d.pop("result"))

        error_message = d.pop("error_message", UNSET)

        next_ = d.pop("next", UNSET)

        tool_call = cls(
            call_id=call_id,
            workspace_id=workspace_id,
            state=state,
            charged_micro_credits=charged_micro_credits,
            error_code=error_code,
            result=result,
            error_message=error_message,
            next_=next_,
        )

        tool_call.additional_properties = d
        return tool_call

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

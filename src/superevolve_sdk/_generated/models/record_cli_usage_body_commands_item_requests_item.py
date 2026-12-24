from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="RecordCliUsageBodyCommandsItemRequestsItem")


@_attrs_define
class RecordCliUsageBodyCommandsItemRequestsItem:
    """
    Attributes:
        service (str):
        operation (str): Such as `GET /v1/eval-runs/{run_id}`, with no parameter's value
        calls (int):
        failed (int):
        duration_ms (int): All of them together
        status (int | Unset): The last failure's, else the last answer's
        request_id (str | Unset): That answer's X-Request-Id
    """

    service: str
    operation: str
    calls: int
    failed: int
    duration_ms: int
    status: int | Unset = UNSET
    request_id: str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        service = self.service

        operation = self.operation

        calls = self.calls

        failed = self.failed

        duration_ms = self.duration_ms

        status = self.status

        request_id = self.request_id

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "service": service,
                "operation": operation,
                "calls": calls,
                "failed": failed,
                "duration_ms": duration_ms,
            }
        )
        if status is not UNSET:
            field_dict["status"] = status
        if request_id is not UNSET:
            field_dict["request_id"] = request_id

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        service = d.pop("service")

        operation = d.pop("operation")

        calls = d.pop("calls")

        failed = d.pop("failed")

        duration_ms = d.pop("duration_ms")

        status = d.pop("status", UNSET)

        request_id = d.pop("request_id", UNSET)

        record_cli_usage_body_commands_item_requests_item = cls(
            service=service,
            operation=operation,
            calls=calls,
            failed=failed,
            duration_ms=duration_ms,
            status=status,
            request_id=request_id,
        )

        return record_cli_usage_body_commands_item_requests_item

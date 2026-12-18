from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="GateSummary")


@_attrs_define
class GateSummary:
    """
    Attributes:
        state (str):
        passed (int):
        failed (int):
        running (int):
        error (int):
        pending (int):
        total (int):
    """

    state: str
    passed: int
    failed: int
    running: int
    error: int
    pending: int
    total: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        state = self.state

        passed = self.passed

        failed = self.failed

        running = self.running

        error = self.error

        pending = self.pending

        total = self.total

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "state": state,
                "passed": passed,
                "failed": failed,
                "running": running,
                "error": error,
                "pending": pending,
                "total": total,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        state = d.pop("state")

        passed = d.pop("passed")

        failed = d.pop("failed")

        running = d.pop("running")

        error = d.pop("error")

        pending = d.pop("pending")

        total = d.pop("total")

        gate_summary = cls(
            state=state,
            passed=passed,
            failed=failed,
            running=running,
            error=error,
            pending=pending,
            total=total,
        )

        gate_summary.additional_properties = d
        return gate_summary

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

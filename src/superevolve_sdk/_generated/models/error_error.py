from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.invalid_task import InvalidTask


T = TypeVar("T", bound="ErrorError")


@_attrs_define
class ErrorError:
    """
    Attributes:
        request_id (str): The request's id, also answered in the `X-Request-Id` header of every answer, error or not,
            and written on the service's log lines about the request: what to quote when asking about a failure. The service
            makes it; one a caller sends is not taken.
        code (str): Stable; clients branch on it, never on the message. One of `x-error-codes`, where its status and
            meaning are; a code not known to the client is treated by its HTTP status.
        message (str):
        retry_after (int | Unset): With a 429 of the account service, the seconds until the same request can go; the
            answer's `Retry-After` header says the same.
        invalid_tasks (list[InvalidTask] | Unset): The tasks a dataset package was refused for, and why (at most 50).
        missing_parts (list[int] | Unset): The parts an upload still lacks (`upload_incomplete`).
    """

    request_id: str
    code: str
    message: str
    retry_after: int | Unset = UNSET
    invalid_tasks: list[InvalidTask] | Unset = UNSET
    missing_parts: list[int] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        request_id = self.request_id

        code = self.code

        message = self.message

        retry_after = self.retry_after

        invalid_tasks: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.invalid_tasks, Unset):
            invalid_tasks = []
            for invalid_tasks_item_data in self.invalid_tasks:
                invalid_tasks_item = invalid_tasks_item_data.to_dict()
                invalid_tasks.append(invalid_tasks_item)

        missing_parts: list[int] | Unset = UNSET
        if not isinstance(self.missing_parts, Unset):
            missing_parts = self.missing_parts

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "request_id": request_id,
                "code": code,
                "message": message,
            }
        )
        if retry_after is not UNSET:
            field_dict["retry_after"] = retry_after
        if invalid_tasks is not UNSET:
            field_dict["invalid_tasks"] = invalid_tasks
        if missing_parts is not UNSET:
            field_dict["missing_parts"] = missing_parts

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.invalid_task import InvalidTask

        d = dict(src_dict)
        request_id = d.pop("request_id")

        code = d.pop("code")

        message = d.pop("message")

        retry_after = d.pop("retry_after", UNSET)

        _invalid_tasks = d.pop("invalid_tasks", UNSET)
        invalid_tasks: list[InvalidTask] | Unset = UNSET
        if _invalid_tasks is not UNSET:
            invalid_tasks = []
            for invalid_tasks_item_data in _invalid_tasks:
                invalid_tasks_item = InvalidTask.from_dict(invalid_tasks_item_data)

                invalid_tasks.append(invalid_tasks_item)

        missing_parts = cast(list[int], d.pop("missing_parts", UNSET))

        error_error = cls(
            request_id=request_id,
            code=code,
            message=message,
            retry_after=retry_after,
            invalid_tasks=invalid_tasks,
            missing_parts=missing_parts,
        )

        error_error.additional_properties = d
        return error_error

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

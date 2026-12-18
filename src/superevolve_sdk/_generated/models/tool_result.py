from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.tool_result_records_item import ToolResultRecordsItem


T = TypeVar("T", bound="ToolResult")


@_attrs_define
class ToolResult:
    """
    Attributes:
        call_id (str):
        observed_at (int): Observation time in Unix seconds
        expires_at (int): Expiration time in Unix seconds
        content_hash (str):
        records (list[ToolResultRecordsItem]):
    """

    call_id: str
    observed_at: int
    expires_at: int
    content_hash: str
    records: list[ToolResultRecordsItem]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        call_id = self.call_id

        observed_at = self.observed_at

        expires_at = self.expires_at

        content_hash = self.content_hash

        records = []
        for records_item_data in self.records:
            records_item = records_item_data.to_dict()
            records.append(records_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "call_id": call_id,
                "observed_at": observed_at,
                "expires_at": expires_at,
                "content_hash": content_hash,
                "records": records,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.tool_result_records_item import ToolResultRecordsItem

        d = dict(src_dict)
        call_id = d.pop("call_id")

        observed_at = d.pop("observed_at")

        expires_at = d.pop("expires_at")

        content_hash = d.pop("content_hash")

        records = []
        _records = d.pop("records")
        for records_item_data in _records:
            records_item = ToolResultRecordsItem.from_dict(records_item_data)

            records.append(records_item)

        tool_result = cls(
            call_id=call_id,
            observed_at=observed_at,
            expires_at=expires_at,
            content_hash=content_hash,
            records=records,
        )

        tool_result.additional_properties = d
        return tool_result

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

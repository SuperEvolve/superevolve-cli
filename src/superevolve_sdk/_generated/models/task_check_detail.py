from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.task_check_detail_summary import TaskCheckDetailSummary


T = TypeVar("T", bound="TaskCheckDetail")


@_attrs_define
class TaskCheckDetail:
    """
    Attributes:
        status (str):
        reused_from (None | str):
        check_id (None | str):
        rollout_id (None | str):
        summary (TaskCheckDetailSummary):
        updated_at (datetime.datetime | None):
    """

    status: str
    reused_from: None | str
    check_id: None | str
    rollout_id: None | str
    summary: TaskCheckDetailSummary
    updated_at: datetime.datetime | None
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        status = self.status

        reused_from: None | str
        reused_from = self.reused_from

        check_id: None | str
        check_id = self.check_id

        rollout_id: None | str
        rollout_id = self.rollout_id

        summary = self.summary.to_dict()

        updated_at: None | str
        if isinstance(self.updated_at, datetime.datetime):
            updated_at = self.updated_at.isoformat()
        else:
            updated_at = self.updated_at

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "status": status,
                "reused_from": reused_from,
                "check_id": check_id,
                "rollout_id": rollout_id,
                "summary": summary,
                "updated_at": updated_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.task_check_detail_summary import TaskCheckDetailSummary

        d = dict(src_dict)
        status = d.pop("status")

        def _parse_reused_from(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        reused_from = _parse_reused_from(d.pop("reused_from"))

        def _parse_check_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        check_id = _parse_check_id(d.pop("check_id"))

        def _parse_rollout_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        rollout_id = _parse_rollout_id(d.pop("rollout_id"))

        summary = TaskCheckDetailSummary.from_dict(d.pop("summary"))

        def _parse_updated_at(data: object) -> datetime.datetime | None:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                updated_at_type_0 = datetime.datetime.fromisoformat(data)

                return updated_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None, data)

        updated_at = _parse_updated_at(d.pop("updated_at"))

        task_check_detail = cls(
            status=status,
            reused_from=reused_from,
            check_id=check_id,
            rollout_id=rollout_id,
            summary=summary,
            updated_at=updated_at,
        )

        task_check_detail.additional_properties = d
        return task_check_detail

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

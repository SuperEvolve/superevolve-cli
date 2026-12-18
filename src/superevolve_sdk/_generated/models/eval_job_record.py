from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.eval_job_record_metrics import EvalJobRecordMetrics


T = TypeVar("T", bound="EvalJobRecord")


@_attrs_define
class EvalJobRecord:
    """An evaluation molt ran on SuperEval, as molt answers it.

    Attributes:
        id (str):
        external_job_id (str): The SuperEval evaluation run
        split (str):
        state (str):
        candidate_id (None | str | Unset):
        run_id (None | str | Unset):
        task_ids (list[str] | None | Unset):
        metrics (EvalJobRecordMetrics | Unset):
        created_at (datetime.datetime | Unset):
    """

    id: str
    external_job_id: str
    split: str
    state: str
    candidate_id: None | str | Unset = UNSET
    run_id: None | str | Unset = UNSET
    task_ids: list[str] | None | Unset = UNSET
    metrics: EvalJobRecordMetrics | Unset = UNSET
    created_at: datetime.datetime | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        external_job_id = self.external_job_id

        split = self.split

        state = self.state

        candidate_id: None | str | Unset
        if isinstance(self.candidate_id, Unset):
            candidate_id = UNSET
        else:
            candidate_id = self.candidate_id

        run_id: None | str | Unset
        if isinstance(self.run_id, Unset):
            run_id = UNSET
        else:
            run_id = self.run_id

        task_ids: list[str] | None | Unset
        if isinstance(self.task_ids, Unset):
            task_ids = UNSET
        elif isinstance(self.task_ids, list):
            task_ids = self.task_ids

        else:
            task_ids = self.task_ids

        metrics: dict[str, Any] | Unset = UNSET
        if not isinstance(self.metrics, Unset):
            metrics = self.metrics.to_dict()

        created_at: str | Unset = UNSET
        if not isinstance(self.created_at, Unset):
            created_at = self.created_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "external_job_id": external_job_id,
                "split": split,
                "state": state,
            }
        )
        if candidate_id is not UNSET:
            field_dict["candidate_id"] = candidate_id
        if run_id is not UNSET:
            field_dict["run_id"] = run_id
        if task_ids is not UNSET:
            field_dict["task_ids"] = task_ids
        if metrics is not UNSET:
            field_dict["metrics"] = metrics
        if created_at is not UNSET:
            field_dict["created_at"] = created_at

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.eval_job_record_metrics import EvalJobRecordMetrics

        d = dict(src_dict)
        id = d.pop("id")

        external_job_id = d.pop("external_job_id")

        split = d.pop("split")

        state = d.pop("state")

        def _parse_candidate_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        candidate_id = _parse_candidate_id(d.pop("candidate_id", UNSET))

        def _parse_run_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        run_id = _parse_run_id(d.pop("run_id", UNSET))

        def _parse_task_ids(data: object) -> list[str] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                task_ids_type_0 = cast(list[str], data)

                return task_ids_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[str] | None | Unset, data)

        task_ids = _parse_task_ids(d.pop("task_ids", UNSET))

        _metrics = d.pop("metrics", UNSET)
        metrics: EvalJobRecordMetrics | Unset
        if isinstance(_metrics, Unset):
            metrics = UNSET
        else:
            metrics = EvalJobRecordMetrics.from_dict(_metrics)

        _created_at = d.pop("created_at", UNSET)
        created_at: datetime.datetime | Unset
        if isinstance(_created_at, Unset):
            created_at = UNSET
        else:
            created_at = datetime.datetime.fromisoformat(_created_at)

        eval_job_record = cls(
            id=id,
            external_job_id=external_job_id,
            split=split,
            state=state,
            candidate_id=candidate_id,
            run_id=run_id,
            task_ids=task_ids,
            metrics=metrics,
            created_at=created_at,
        )

        eval_job_record.additional_properties = d
        return eval_job_record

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

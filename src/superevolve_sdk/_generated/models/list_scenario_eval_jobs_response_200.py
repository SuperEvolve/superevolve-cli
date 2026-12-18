from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.eval_job_record import EvalJobRecord


T = TypeVar("T", bound="ListScenarioEvalJobsResponse200")


@_attrs_define
class ListScenarioEvalJobsResponse200:
    """
    Attributes:
        eval_jobs (list[EvalJobRecord]):
    """

    eval_jobs: list[EvalJobRecord]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        eval_jobs = []
        for eval_jobs_item_data in self.eval_jobs:
            eval_jobs_item = eval_jobs_item_data.to_dict()
            eval_jobs.append(eval_jobs_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "eval_jobs": eval_jobs,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.eval_job_record import EvalJobRecord

        d = dict(src_dict)
        eval_jobs = []
        _eval_jobs = d.pop("eval_jobs")
        for eval_jobs_item_data in _eval_jobs:
            eval_jobs_item = EvalJobRecord.from_dict(eval_jobs_item_data)

            eval_jobs.append(eval_jobs_item)

        list_scenario_eval_jobs_response_200 = cls(
            eval_jobs=eval_jobs,
        )

        list_scenario_eval_jobs_response_200.additional_properties = d
        return list_scenario_eval_jobs_response_200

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

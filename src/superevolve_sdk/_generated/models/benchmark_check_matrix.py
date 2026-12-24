from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.benchmark_check_matrix_gates import BenchmarkCheckMatrixGates
    from ..models.benchmark_check_matrix_rollout_means import (
        BenchmarkCheckMatrixRolloutMeans,
    )
    from ..models.benchmark_check_matrix_tasks_item import BenchmarkCheckMatrixTasksItem


T = TypeVar("T", bound="BenchmarkCheckMatrix")


@_attrs_define
class BenchmarkCheckMatrix:
    """
    Attributes:
        benchmark (str):
        version (int):
        version_tag (str):
        is_default (bool):
        version_id (str):
        commit_sha (None | str):
        commit_message (str):
        verified (bool): All tasks have passing static, sandbox and agent checks and recorded rollout scores. Dataset-
            wide difficulty is assessed separately by the authoring job.
        verified_at (datetime.datetime | None):
        gates (BenchmarkCheckMatrixGates):
        rollout_means (BenchmarkCheckMatrixRolloutMeans):
        tasks (list[BenchmarkCheckMatrixTasksItem]):
    """

    benchmark: str
    version: int
    version_tag: str
    is_default: bool
    version_id: str
    commit_sha: None | str
    commit_message: str
    verified: bool
    verified_at: datetime.datetime | None
    gates: BenchmarkCheckMatrixGates
    rollout_means: BenchmarkCheckMatrixRolloutMeans
    tasks: list[BenchmarkCheckMatrixTasksItem]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        benchmark = self.benchmark

        version = self.version

        version_tag = self.version_tag

        is_default = self.is_default

        version_id = self.version_id

        commit_sha: None | str
        commit_sha = self.commit_sha

        commit_message = self.commit_message

        verified = self.verified

        verified_at: None | str
        if isinstance(self.verified_at, datetime.datetime):
            verified_at = self.verified_at.isoformat()
        else:
            verified_at = self.verified_at

        gates = self.gates.to_dict()

        rollout_means = self.rollout_means.to_dict()

        tasks = []
        for tasks_item_data in self.tasks:
            tasks_item = tasks_item_data.to_dict()
            tasks.append(tasks_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "benchmark": benchmark,
                "version": version,
                "version_tag": version_tag,
                "is_default": is_default,
                "version_id": version_id,
                "commit_sha": commit_sha,
                "commit_message": commit_message,
                "verified": verified,
                "verified_at": verified_at,
                "gates": gates,
                "rollout_means": rollout_means,
                "tasks": tasks,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.benchmark_check_matrix_gates import BenchmarkCheckMatrixGates
        from ..models.benchmark_check_matrix_rollout_means import (
            BenchmarkCheckMatrixRolloutMeans,
        )
        from ..models.benchmark_check_matrix_tasks_item import (
            BenchmarkCheckMatrixTasksItem,
        )

        d = dict(src_dict)
        benchmark = d.pop("benchmark")

        version = d.pop("version")

        version_tag = d.pop("version_tag")

        is_default = d.pop("is_default")

        version_id = d.pop("version_id")

        def _parse_commit_sha(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        commit_sha = _parse_commit_sha(d.pop("commit_sha"))

        commit_message = d.pop("commit_message")

        verified = d.pop("verified")

        def _parse_verified_at(data: object) -> datetime.datetime | None:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                verified_at_type_0 = datetime.datetime.fromisoformat(data)

                return verified_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None, data)

        verified_at = _parse_verified_at(d.pop("verified_at"))

        gates = BenchmarkCheckMatrixGates.from_dict(d.pop("gates"))

        rollout_means = BenchmarkCheckMatrixRolloutMeans.from_dict(
            d.pop("rollout_means")
        )

        tasks = []
        _tasks = d.pop("tasks")
        for tasks_item_data in _tasks:
            tasks_item = BenchmarkCheckMatrixTasksItem.from_dict(tasks_item_data)

            tasks.append(tasks_item)

        benchmark_check_matrix = cls(
            benchmark=benchmark,
            version=version,
            version_tag=version_tag,
            is_default=is_default,
            version_id=version_id,
            commit_sha=commit_sha,
            commit_message=commit_message,
            verified=verified,
            verified_at=verified_at,
            gates=gates,
            rollout_means=rollout_means,
            tasks=tasks,
        )

        benchmark_check_matrix.additional_properties = d
        return benchmark_check_matrix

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

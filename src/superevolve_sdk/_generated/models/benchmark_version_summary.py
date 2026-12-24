from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.benchmark_version_summary_gates import BenchmarkVersionSummaryGates
    from ..models.benchmark_version_summary_splits import BenchmarkVersionSummarySplits


T = TypeVar("T", bound="BenchmarkVersionSummary")


@_attrs_define
class BenchmarkVersionSummary:
    """
    Attributes:
        version (int):
        version_tag (str):
        is_default (bool):
        version_id (str):
        commit_sha (None | str):
        commit_message (str):
        parent_version_id (None | str):
        parent_version_tag (None | str):
        task_count (int):
        splits (BenchmarkVersionSummarySplits):
        holdout (list[str]):
        description (str):
        runtime (None | str):
        verified (bool): All tasks have passing static, sandbox and agent checks and recorded rollout scores. Dataset-
            wide difficulty is assessed separately by the authoring job.
        verified_at (datetime.datetime | None):
        gates (BenchmarkVersionSummaryGates):
        created_at (datetime.datetime):
    """

    version: int
    version_tag: str
    is_default: bool
    version_id: str
    commit_sha: None | str
    commit_message: str
    parent_version_id: None | str
    parent_version_tag: None | str
    task_count: int
    splits: BenchmarkVersionSummarySplits
    holdout: list[str]
    description: str
    runtime: None | str
    verified: bool
    verified_at: datetime.datetime | None
    gates: BenchmarkVersionSummaryGates
    created_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        version = self.version

        version_tag = self.version_tag

        is_default = self.is_default

        version_id = self.version_id

        commit_sha: None | str
        commit_sha = self.commit_sha

        commit_message = self.commit_message

        parent_version_id: None | str
        parent_version_id = self.parent_version_id

        parent_version_tag: None | str
        parent_version_tag = self.parent_version_tag

        task_count = self.task_count

        splits = self.splits.to_dict()

        holdout = self.holdout

        description = self.description

        runtime: None | str
        runtime = self.runtime

        verified = self.verified

        verified_at: None | str
        if isinstance(self.verified_at, datetime.datetime):
            verified_at = self.verified_at.isoformat()
        else:
            verified_at = self.verified_at

        gates = self.gates.to_dict()

        created_at = self.created_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "version": version,
                "version_tag": version_tag,
                "is_default": is_default,
                "version_id": version_id,
                "commit_sha": commit_sha,
                "commit_message": commit_message,
                "parent_version_id": parent_version_id,
                "parent_version_tag": parent_version_tag,
                "task_count": task_count,
                "splits": splits,
                "holdout": holdout,
                "description": description,
                "runtime": runtime,
                "verified": verified,
                "verified_at": verified_at,
                "gates": gates,
                "created_at": created_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.benchmark_version_summary_gates import (
            BenchmarkVersionSummaryGates,
        )
        from ..models.benchmark_version_summary_splits import (
            BenchmarkVersionSummarySplits,
        )

        d = dict(src_dict)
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

        def _parse_parent_version_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        parent_version_id = _parse_parent_version_id(d.pop("parent_version_id"))

        def _parse_parent_version_tag(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        parent_version_tag = _parse_parent_version_tag(d.pop("parent_version_tag"))

        task_count = d.pop("task_count")

        splits = BenchmarkVersionSummarySplits.from_dict(d.pop("splits"))

        holdout = cast(list[str], d.pop("holdout"))

        description = d.pop("description")

        def _parse_runtime(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        runtime = _parse_runtime(d.pop("runtime"))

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

        gates = BenchmarkVersionSummaryGates.from_dict(d.pop("gates"))

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        benchmark_version_summary = cls(
            version=version,
            version_tag=version_tag,
            is_default=is_default,
            version_id=version_id,
            commit_sha=commit_sha,
            commit_message=commit_message,
            parent_version_id=parent_version_id,
            parent_version_tag=parent_version_tag,
            task_count=task_count,
            splits=splits,
            holdout=holdout,
            description=description,
            runtime=runtime,
            verified=verified,
            verified_at=verified_at,
            gates=gates,
            created_at=created_at,
        )

        benchmark_version_summary.additional_properties = d
        return benchmark_version_summary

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

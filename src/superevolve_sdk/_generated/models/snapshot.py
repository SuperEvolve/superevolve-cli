from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.snapshot_bundle_artifact import SnapshotBundleArtifact
    from ..models.snapshot_metrics import SnapshotMetrics
    from ..models.snapshot_objective_values import SnapshotObjectiveValues


T = TypeVar("T", bound="Snapshot")


@_attrs_define
class Snapshot:
    """A verified version of a scenario, as molt answers it.

    Attributes:
        model (str):
        id (str):
        benchmark (str): The benchmark version its scores were measured on: the benchmark of the run that made it (for a
            run started here, a benchmark version id, `bnv_…`), or the scenario's benchmark name for the seed snapshot,
            which is not scored. Scores are compared only between snapshots on the same benchmark: molt's frontier
            (`pareto_snapshot_ids`) and the console never put two versions' scores side by side
        primary_score (float | None): The score molt recorded when it picked the snapshot, on the run's dev split; new-
            version acceptance evaluates on test instead and does not use it
        scenario_id (str | Unset):
        commit_number (int | Unset):
        candidate_id (str | Unset):
        component_name (str | Unset):
        active (bool | Unset):
        objective_values (SnapshotObjectiveValues | Unset): Per-trial mean values for each scenario objective on the dev
            validation split
        metrics (SnapshotMetrics | Unset): molt's summary of the evaluation it picked the snapshot by
        reason (str | Unset):
        promoted_at (datetime.datetime | Unset):
        bundle_artifact (SnapshotBundleArtifact | Unset):
    """

    model: str
    id: str
    benchmark: str
    primary_score: float | None
    scenario_id: str | Unset = UNSET
    commit_number: int | Unset = UNSET
    candidate_id: str | Unset = UNSET
    component_name: str | Unset = UNSET
    active: bool | Unset = UNSET
    objective_values: SnapshotObjectiveValues | Unset = UNSET
    metrics: SnapshotMetrics | Unset = UNSET
    reason: str | Unset = UNSET
    promoted_at: datetime.datetime | Unset = UNSET
    bundle_artifact: SnapshotBundleArtifact | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        model = self.model

        id = self.id

        benchmark = self.benchmark

        primary_score: float | None
        primary_score = self.primary_score

        scenario_id = self.scenario_id

        commit_number = self.commit_number

        candidate_id = self.candidate_id

        component_name = self.component_name

        active = self.active

        objective_values: dict[str, Any] | Unset = UNSET
        if not isinstance(self.objective_values, Unset):
            objective_values = self.objective_values.to_dict()

        metrics: dict[str, Any] | Unset = UNSET
        if not isinstance(self.metrics, Unset):
            metrics = self.metrics.to_dict()

        reason = self.reason

        promoted_at: str | Unset = UNSET
        if not isinstance(self.promoted_at, Unset):
            promoted_at = self.promoted_at.isoformat()

        bundle_artifact: dict[str, Any] | Unset = UNSET
        if not isinstance(self.bundle_artifact, Unset):
            bundle_artifact = self.bundle_artifact.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "model": model,
                "id": id,
                "benchmark": benchmark,
                "primary_score": primary_score,
            }
        )
        if scenario_id is not UNSET:
            field_dict["scenario_id"] = scenario_id
        if commit_number is not UNSET:
            field_dict["commit_number"] = commit_number
        if candidate_id is not UNSET:
            field_dict["candidate_id"] = candidate_id
        if component_name is not UNSET:
            field_dict["component_name"] = component_name
        if active is not UNSET:
            field_dict["active"] = active
        if objective_values is not UNSET:
            field_dict["objective_values"] = objective_values
        if metrics is not UNSET:
            field_dict["metrics"] = metrics
        if reason is not UNSET:
            field_dict["reason"] = reason
        if promoted_at is not UNSET:
            field_dict["promoted_at"] = promoted_at
        if bundle_artifact is not UNSET:
            field_dict["bundle_artifact"] = bundle_artifact

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.snapshot_bundle_artifact import SnapshotBundleArtifact
        from ..models.snapshot_metrics import SnapshotMetrics
        from ..models.snapshot_objective_values import SnapshotObjectiveValues

        d = dict(src_dict)
        model = d.pop("model")

        id = d.pop("id")

        benchmark = d.pop("benchmark")

        def _parse_primary_score(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        primary_score = _parse_primary_score(d.pop("primary_score"))

        scenario_id = d.pop("scenario_id", UNSET)

        commit_number = d.pop("commit_number", UNSET)

        candidate_id = d.pop("candidate_id", UNSET)

        component_name = d.pop("component_name", UNSET)

        active = d.pop("active", UNSET)

        _objective_values = d.pop("objective_values", UNSET)
        objective_values: SnapshotObjectiveValues | Unset
        if isinstance(_objective_values, Unset):
            objective_values = UNSET
        else:
            objective_values = SnapshotObjectiveValues.from_dict(_objective_values)

        _metrics = d.pop("metrics", UNSET)
        metrics: SnapshotMetrics | Unset
        if isinstance(_metrics, Unset):
            metrics = UNSET
        else:
            metrics = SnapshotMetrics.from_dict(_metrics)

        reason = d.pop("reason", UNSET)

        _promoted_at = d.pop("promoted_at", UNSET)
        promoted_at: datetime.datetime | Unset
        if isinstance(_promoted_at, Unset):
            promoted_at = UNSET
        else:
            promoted_at = datetime.datetime.fromisoformat(_promoted_at)

        _bundle_artifact = d.pop("bundle_artifact", UNSET)
        bundle_artifact: SnapshotBundleArtifact | Unset
        if isinstance(_bundle_artifact, Unset):
            bundle_artifact = UNSET
        else:
            bundle_artifact = SnapshotBundleArtifact.from_dict(_bundle_artifact)

        snapshot = cls(
            model=model,
            id=id,
            benchmark=benchmark,
            primary_score=primary_score,
            scenario_id=scenario_id,
            commit_number=commit_number,
            candidate_id=candidate_id,
            component_name=component_name,
            active=active,
            objective_values=objective_values,
            metrics=metrics,
            reason=reason,
            promoted_at=promoted_at,
            bundle_artifact=bundle_artifact,
        )

        snapshot.additional_properties = d
        return snapshot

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

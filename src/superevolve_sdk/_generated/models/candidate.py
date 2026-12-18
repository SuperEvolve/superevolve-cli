from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.candidate_eval_metrics import CandidateEvalMetrics
    from ..models.candidate_notes import CandidateNotes
    from ..models.candidate_objective_values import CandidateObjectiveValues
    from ..models.candidate_provenance import CandidateProvenance


T = TypeVar("T", bound="Candidate")


@_attrs_define
class Candidate:
    """A change molt proposed during evolution, as molt answers it.

    Attributes:
        id (str):
        parent_candidate_id (None | str | Unset):
        run_id (None | str | Unset):
        generation (int | Unset):
        status (str | Unset):
        primary_score (float | None | Unset):
        objective_values (CandidateObjectiveValues | Unset):
        summary_md (str | Unset):
        provenance (CandidateProvenance | Unset): Host-computed provenance and validated semantic hypothesis for a
            candidate.
        eval_metrics (CandidateEvalMetrics | Unset):
        notes (CandidateNotes | Unset):
        created_at (datetime.datetime | Unset):
    """

    id: str
    parent_candidate_id: None | str | Unset = UNSET
    run_id: None | str | Unset = UNSET
    generation: int | Unset = UNSET
    status: str | Unset = UNSET
    primary_score: float | None | Unset = UNSET
    objective_values: CandidateObjectiveValues | Unset = UNSET
    summary_md: str | Unset = UNSET
    provenance: CandidateProvenance | Unset = UNSET
    eval_metrics: CandidateEvalMetrics | Unset = UNSET
    notes: CandidateNotes | Unset = UNSET
    created_at: datetime.datetime | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        parent_candidate_id: None | str | Unset
        if isinstance(self.parent_candidate_id, Unset):
            parent_candidate_id = UNSET
        else:
            parent_candidate_id = self.parent_candidate_id

        run_id: None | str | Unset
        if isinstance(self.run_id, Unset):
            run_id = UNSET
        else:
            run_id = self.run_id

        generation = self.generation

        status = self.status

        primary_score: float | None | Unset
        if isinstance(self.primary_score, Unset):
            primary_score = UNSET
        else:
            primary_score = self.primary_score

        objective_values: dict[str, Any] | Unset = UNSET
        if not isinstance(self.objective_values, Unset):
            objective_values = self.objective_values.to_dict()

        summary_md = self.summary_md

        provenance: dict[str, Any] | Unset = UNSET
        if not isinstance(self.provenance, Unset):
            provenance = self.provenance.to_dict()

        eval_metrics: dict[str, Any] | Unset = UNSET
        if not isinstance(self.eval_metrics, Unset):
            eval_metrics = self.eval_metrics.to_dict()

        notes: dict[str, Any] | Unset = UNSET
        if not isinstance(self.notes, Unset):
            notes = self.notes.to_dict()

        created_at: str | Unset = UNSET
        if not isinstance(self.created_at, Unset):
            created_at = self.created_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
            }
        )
        if parent_candidate_id is not UNSET:
            field_dict["parent_candidate_id"] = parent_candidate_id
        if run_id is not UNSET:
            field_dict["run_id"] = run_id
        if generation is not UNSET:
            field_dict["generation"] = generation
        if status is not UNSET:
            field_dict["status"] = status
        if primary_score is not UNSET:
            field_dict["primary_score"] = primary_score
        if objective_values is not UNSET:
            field_dict["objective_values"] = objective_values
        if summary_md is not UNSET:
            field_dict["summary_md"] = summary_md
        if provenance is not UNSET:
            field_dict["provenance"] = provenance
        if eval_metrics is not UNSET:
            field_dict["eval_metrics"] = eval_metrics
        if notes is not UNSET:
            field_dict["notes"] = notes
        if created_at is not UNSET:
            field_dict["created_at"] = created_at

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.candidate_eval_metrics import CandidateEvalMetrics
        from ..models.candidate_notes import CandidateNotes
        from ..models.candidate_objective_values import CandidateObjectiveValues
        from ..models.candidate_provenance import CandidateProvenance

        d = dict(src_dict)
        id = d.pop("id")

        def _parse_parent_candidate_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        parent_candidate_id = _parse_parent_candidate_id(
            d.pop("parent_candidate_id", UNSET)
        )

        def _parse_run_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        run_id = _parse_run_id(d.pop("run_id", UNSET))

        generation = d.pop("generation", UNSET)

        status = d.pop("status", UNSET)

        def _parse_primary_score(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        primary_score = _parse_primary_score(d.pop("primary_score", UNSET))

        _objective_values = d.pop("objective_values", UNSET)
        objective_values: CandidateObjectiveValues | Unset
        if isinstance(_objective_values, Unset):
            objective_values = UNSET
        else:
            objective_values = CandidateObjectiveValues.from_dict(_objective_values)

        summary_md = d.pop("summary_md", UNSET)

        _provenance = d.pop("provenance", UNSET)
        provenance: CandidateProvenance | Unset
        if isinstance(_provenance, Unset):
            provenance = UNSET
        else:
            provenance = CandidateProvenance.from_dict(_provenance)

        _eval_metrics = d.pop("eval_metrics", UNSET)
        eval_metrics: CandidateEvalMetrics | Unset
        if isinstance(_eval_metrics, Unset):
            eval_metrics = UNSET
        else:
            eval_metrics = CandidateEvalMetrics.from_dict(_eval_metrics)

        _notes = d.pop("notes", UNSET)
        notes: CandidateNotes | Unset
        if isinstance(_notes, Unset):
            notes = UNSET
        else:
            notes = CandidateNotes.from_dict(_notes)

        _created_at = d.pop("created_at", UNSET)
        created_at: datetime.datetime | Unset
        if isinstance(_created_at, Unset):
            created_at = UNSET
        else:
            created_at = datetime.datetime.fromisoformat(_created_at)

        candidate = cls(
            id=id,
            parent_candidate_id=parent_candidate_id,
            run_id=run_id,
            generation=generation,
            status=status,
            primary_score=primary_score,
            objective_values=objective_values,
            summary_md=summary_md,
            provenance=provenance,
            eval_metrics=eval_metrics,
            notes=notes,
            created_at=created_at,
        )

        candidate.additional_properties = d
        return candidate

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

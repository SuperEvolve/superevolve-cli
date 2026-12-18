from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.candidate_provenance_train_objectives import (
        CandidateProvenanceTrainObjectives,
    )


T = TypeVar("T", bound="CandidateProvenance")


@_attrs_define
class CandidateProvenance:
    """Host-computed provenance and validated semantic hypothesis for a candidate.

    Attributes:
        method (str | Unset):
        parent_candidate_ids (list[str] | Unset):
        target_objectives (list[str] | Unset):
        hypothesis (str | Unset):
        changed_paths (list[str] | Unset):
        train_trials (int | Unset):
        train_objectives (CandidateProvenanceTrainObjectives | Unset):
        guidance_ids (list[str] | Unset):
    """

    method: str | Unset = UNSET
    parent_candidate_ids: list[str] | Unset = UNSET
    target_objectives: list[str] | Unset = UNSET
    hypothesis: str | Unset = UNSET
    changed_paths: list[str] | Unset = UNSET
    train_trials: int | Unset = UNSET
    train_objectives: CandidateProvenanceTrainObjectives | Unset = UNSET
    guidance_ids: list[str] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        method = self.method

        parent_candidate_ids: list[str] | Unset = UNSET
        if not isinstance(self.parent_candidate_ids, Unset):
            parent_candidate_ids = self.parent_candidate_ids

        target_objectives: list[str] | Unset = UNSET
        if not isinstance(self.target_objectives, Unset):
            target_objectives = self.target_objectives

        hypothesis = self.hypothesis

        changed_paths: list[str] | Unset = UNSET
        if not isinstance(self.changed_paths, Unset):
            changed_paths = self.changed_paths

        train_trials = self.train_trials

        train_objectives: dict[str, Any] | Unset = UNSET
        if not isinstance(self.train_objectives, Unset):
            train_objectives = self.train_objectives.to_dict()

        guidance_ids: list[str] | Unset = UNSET
        if not isinstance(self.guidance_ids, Unset):
            guidance_ids = self.guidance_ids

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if method is not UNSET:
            field_dict["method"] = method
        if parent_candidate_ids is not UNSET:
            field_dict["parent_candidate_ids"] = parent_candidate_ids
        if target_objectives is not UNSET:
            field_dict["target_objectives"] = target_objectives
        if hypothesis is not UNSET:
            field_dict["hypothesis"] = hypothesis
        if changed_paths is not UNSET:
            field_dict["changed_paths"] = changed_paths
        if train_trials is not UNSET:
            field_dict["train_trials"] = train_trials
        if train_objectives is not UNSET:
            field_dict["train_objectives"] = train_objectives
        if guidance_ids is not UNSET:
            field_dict["guidance_ids"] = guidance_ids

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.candidate_provenance_train_objectives import (
            CandidateProvenanceTrainObjectives,
        )

        d = dict(src_dict)
        method = d.pop("method", UNSET)

        parent_candidate_ids = cast(list[str], d.pop("parent_candidate_ids", UNSET))

        target_objectives = cast(list[str], d.pop("target_objectives", UNSET))

        hypothesis = d.pop("hypothesis", UNSET)

        changed_paths = cast(list[str], d.pop("changed_paths", UNSET))

        train_trials = d.pop("train_trials", UNSET)

        _train_objectives = d.pop("train_objectives", UNSET)
        train_objectives: CandidateProvenanceTrainObjectives | Unset
        if isinstance(_train_objectives, Unset):
            train_objectives = UNSET
        else:
            train_objectives = CandidateProvenanceTrainObjectives.from_dict(
                _train_objectives
            )

        guidance_ids = cast(list[str], d.pop("guidance_ids", UNSET))

        candidate_provenance = cls(
            method=method,
            parent_candidate_ids=parent_candidate_ids,
            target_objectives=target_objectives,
            hypothesis=hypothesis,
            changed_paths=changed_paths,
            train_trials=train_trials,
            train_objectives=train_objectives,
            guidance_ids=guidance_ids,
        )

        candidate_provenance.additional_properties = d
        return candidate_provenance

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

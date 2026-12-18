from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.search_node_dev_objectives import SearchNodeDevObjectives
    from ..models.search_node_train_objectives import SearchNodeTrainObjectives


T = TypeVar("T", bound="SearchNode")


@_attrs_define
class SearchNode:
    """Unified search topology DAG node supporting linear, tree, and multi-parent crossover search.

    Attributes:
        id (str):
        parent_ids (list[str]):
        state (str):
        run_id (None | str | Unset):
        snapshot_id (None | str | Unset):
        commit_number (int | None | Unset):
        pareto_optimal (bool | Unset):
        hypothesis (str | Unset):
        changed_paths (list[str] | Unset):
        target_objectives (list[str] | Unset):
        guidance_ids (list[str] | Unset):
        train_trials (int | Unset):
        train_objectives (SearchNodeTrainObjectives | Unset):
        dev_objectives (SearchNodeDevObjectives | Unset):
        primary_score (float | None | Unset):
        created_at (datetime.datetime | Unset):
    """

    id: str
    parent_ids: list[str]
    state: str
    run_id: None | str | Unset = UNSET
    snapshot_id: None | str | Unset = UNSET
    commit_number: int | None | Unset = UNSET
    pareto_optimal: bool | Unset = UNSET
    hypothesis: str | Unset = UNSET
    changed_paths: list[str] | Unset = UNSET
    target_objectives: list[str] | Unset = UNSET
    guidance_ids: list[str] | Unset = UNSET
    train_trials: int | Unset = UNSET
    train_objectives: SearchNodeTrainObjectives | Unset = UNSET
    dev_objectives: SearchNodeDevObjectives | Unset = UNSET
    primary_score: float | None | Unset = UNSET
    created_at: datetime.datetime | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        parent_ids = self.parent_ids

        state = self.state

        run_id: None | str | Unset
        if isinstance(self.run_id, Unset):
            run_id = UNSET
        else:
            run_id = self.run_id

        snapshot_id: None | str | Unset
        if isinstance(self.snapshot_id, Unset):
            snapshot_id = UNSET
        else:
            snapshot_id = self.snapshot_id

        commit_number: int | None | Unset
        if isinstance(self.commit_number, Unset):
            commit_number = UNSET
        else:
            commit_number = self.commit_number

        pareto_optimal = self.pareto_optimal

        hypothesis = self.hypothesis

        changed_paths: list[str] | Unset = UNSET
        if not isinstance(self.changed_paths, Unset):
            changed_paths = self.changed_paths

        target_objectives: list[str] | Unset = UNSET
        if not isinstance(self.target_objectives, Unset):
            target_objectives = self.target_objectives

        guidance_ids: list[str] | Unset = UNSET
        if not isinstance(self.guidance_ids, Unset):
            guidance_ids = self.guidance_ids

        train_trials = self.train_trials

        train_objectives: dict[str, Any] | Unset = UNSET
        if not isinstance(self.train_objectives, Unset):
            train_objectives = self.train_objectives.to_dict()

        dev_objectives: dict[str, Any] | Unset = UNSET
        if not isinstance(self.dev_objectives, Unset):
            dev_objectives = self.dev_objectives.to_dict()

        primary_score: float | None | Unset
        if isinstance(self.primary_score, Unset):
            primary_score = UNSET
        else:
            primary_score = self.primary_score

        created_at: str | Unset = UNSET
        if not isinstance(self.created_at, Unset):
            created_at = self.created_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "parent_ids": parent_ids,
                "state": state,
            }
        )
        if run_id is not UNSET:
            field_dict["run_id"] = run_id
        if snapshot_id is not UNSET:
            field_dict["snapshot_id"] = snapshot_id
        if commit_number is not UNSET:
            field_dict["commit_number"] = commit_number
        if pareto_optimal is not UNSET:
            field_dict["pareto_optimal"] = pareto_optimal
        if hypothesis is not UNSET:
            field_dict["hypothesis"] = hypothesis
        if changed_paths is not UNSET:
            field_dict["changed_paths"] = changed_paths
        if target_objectives is not UNSET:
            field_dict["target_objectives"] = target_objectives
        if guidance_ids is not UNSET:
            field_dict["guidance_ids"] = guidance_ids
        if train_trials is not UNSET:
            field_dict["train_trials"] = train_trials
        if train_objectives is not UNSET:
            field_dict["train_objectives"] = train_objectives
        if dev_objectives is not UNSET:
            field_dict["dev_objectives"] = dev_objectives
        if primary_score is not UNSET:
            field_dict["primary_score"] = primary_score
        if created_at is not UNSET:
            field_dict["created_at"] = created_at

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.search_node_dev_objectives import SearchNodeDevObjectives
        from ..models.search_node_train_objectives import SearchNodeTrainObjectives

        d = dict(src_dict)
        id = d.pop("id")

        parent_ids = cast(list[str], d.pop("parent_ids"))

        state = d.pop("state")

        def _parse_run_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        run_id = _parse_run_id(d.pop("run_id", UNSET))

        def _parse_snapshot_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        snapshot_id = _parse_snapshot_id(d.pop("snapshot_id", UNSET))

        def _parse_commit_number(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        commit_number = _parse_commit_number(d.pop("commit_number", UNSET))

        pareto_optimal = d.pop("pareto_optimal", UNSET)

        hypothesis = d.pop("hypothesis", UNSET)

        changed_paths = cast(list[str], d.pop("changed_paths", UNSET))

        target_objectives = cast(list[str], d.pop("target_objectives", UNSET))

        guidance_ids = cast(list[str], d.pop("guidance_ids", UNSET))

        train_trials = d.pop("train_trials", UNSET)

        _train_objectives = d.pop("train_objectives", UNSET)
        train_objectives: SearchNodeTrainObjectives | Unset
        if isinstance(_train_objectives, Unset):
            train_objectives = UNSET
        else:
            train_objectives = SearchNodeTrainObjectives.from_dict(_train_objectives)

        _dev_objectives = d.pop("dev_objectives", UNSET)
        dev_objectives: SearchNodeDevObjectives | Unset
        if isinstance(_dev_objectives, Unset):
            dev_objectives = UNSET
        else:
            dev_objectives = SearchNodeDevObjectives.from_dict(_dev_objectives)

        def _parse_primary_score(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        primary_score = _parse_primary_score(d.pop("primary_score", UNSET))

        _created_at = d.pop("created_at", UNSET)
        created_at: datetime.datetime | Unset
        if isinstance(_created_at, Unset):
            created_at = UNSET
        else:
            created_at = datetime.datetime.fromisoformat(_created_at)

        search_node = cls(
            id=id,
            parent_ids=parent_ids,
            state=state,
            run_id=run_id,
            snapshot_id=snapshot_id,
            commit_number=commit_number,
            pareto_optimal=pareto_optimal,
            hypothesis=hypothesis,
            changed_paths=changed_paths,
            target_objectives=target_objectives,
            guidance_ids=guidance_ids,
            train_trials=train_trials,
            train_objectives=train_objectives,
            dev_objectives=dev_objectives,
            primary_score=primary_score,
            created_at=created_at,
        )

        search_node.additional_properties = d
        return search_node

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

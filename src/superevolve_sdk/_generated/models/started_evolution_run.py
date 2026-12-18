from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.evolution_run import EvolutionRun
    from ..models.started_evolution_run_initial_job import StartedEvolutionRunInitialJob


T = TypeVar("T", bound="StartedEvolutionRun")


@_attrs_define
class StartedEvolutionRun:
    """
    Attributes:
        run (EvolutionRun): molt's evolution run, as molt answers it, with the hosted session it was started from.
        initial_job (StartedEvolutionRunInitialJob | Unset): molt's first job of the run
    """

    run: EvolutionRun
    initial_job: StartedEvolutionRunInitialJob | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        run = self.run.to_dict()

        initial_job: dict[str, Any] | Unset = UNSET
        if not isinstance(self.initial_job, Unset):
            initial_job = self.initial_job.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "run": run,
            }
        )
        if initial_job is not UNSET:
            field_dict["initial_job"] = initial_job

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.evolution_run import EvolutionRun
        from ..models.started_evolution_run_initial_job import (
            StartedEvolutionRunInitialJob,
        )

        d = dict(src_dict)
        run = EvolutionRun.from_dict(d.pop("run"))

        _initial_job = d.pop("initial_job", UNSET)
        initial_job: StartedEvolutionRunInitialJob | Unset
        if isinstance(_initial_job, Unset):
            initial_job = UNSET
        else:
            initial_job = StartedEvolutionRunInitialJob.from_dict(_initial_job)

        started_evolution_run = cls(
            run=run,
            initial_job=initial_job,
        )

        started_evolution_run.additional_properties = d
        return started_evolution_run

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

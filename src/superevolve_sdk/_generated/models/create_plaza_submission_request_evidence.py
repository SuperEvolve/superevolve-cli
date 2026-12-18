from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.create_plaza_submission_request_evidence_kind import (
    CreatePlazaSubmissionRequestEvidenceKind,
)
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.create_plaza_submission_request_evidence_benchmarks_item import (
        CreatePlazaSubmissionRequestEvidenceBenchmarksItem,
    )
    from ..models.create_plaza_submission_request_evidence_samples_item import (
        CreatePlazaSubmissionRequestEvidenceSamplesItem,
    )


T = TypeVar("T", bound="CreatePlazaSubmissionRequestEvidence")


@_attrs_define
class CreatePlazaSubmissionRequestEvidence:
    """
    Attributes:
        kind (CreatePlazaSubmissionRequestEvidenceKind):
        summary (str | Unset):
        benchmarks (list[CreatePlazaSubmissionRequestEvidenceBenchmarksItem] | Unset):
        samples (list[CreatePlazaSubmissionRequestEvidenceSamplesItem] | Unset):
    """

    kind: CreatePlazaSubmissionRequestEvidenceKind
    summary: str | Unset = UNSET
    benchmarks: list[CreatePlazaSubmissionRequestEvidenceBenchmarksItem] | Unset = UNSET
    samples: list[CreatePlazaSubmissionRequestEvidenceSamplesItem] | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        kind = self.kind.value

        summary = self.summary

        benchmarks: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.benchmarks, Unset):
            benchmarks = []
            for benchmarks_item_data in self.benchmarks:
                benchmarks_item = benchmarks_item_data.to_dict()
                benchmarks.append(benchmarks_item)

        samples: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.samples, Unset):
            samples = []
            for samples_item_data in self.samples:
                samples_item = samples_item_data.to_dict()
                samples.append(samples_item)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "kind": kind,
            }
        )
        if summary is not UNSET:
            field_dict["summary"] = summary
        if benchmarks is not UNSET:
            field_dict["benchmarks"] = benchmarks
        if samples is not UNSET:
            field_dict["samples"] = samples

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.create_plaza_submission_request_evidence_benchmarks_item import (
            CreatePlazaSubmissionRequestEvidenceBenchmarksItem,
        )
        from ..models.create_plaza_submission_request_evidence_samples_item import (
            CreatePlazaSubmissionRequestEvidenceSamplesItem,
        )

        d = dict(src_dict)
        kind = CreatePlazaSubmissionRequestEvidenceKind(d.pop("kind"))

        summary = d.pop("summary", UNSET)

        _benchmarks = d.pop("benchmarks", UNSET)
        benchmarks: list[CreatePlazaSubmissionRequestEvidenceBenchmarksItem] | Unset = (
            UNSET
        )
        if _benchmarks is not UNSET:
            benchmarks = []
            for benchmarks_item_data in _benchmarks:
                benchmarks_item = (
                    CreatePlazaSubmissionRequestEvidenceBenchmarksItem.from_dict(
                        benchmarks_item_data
                    )
                )

                benchmarks.append(benchmarks_item)

        _samples = d.pop("samples", UNSET)
        samples: list[CreatePlazaSubmissionRequestEvidenceSamplesItem] | Unset = UNSET
        if _samples is not UNSET:
            samples = []
            for samples_item_data in _samples:
                samples_item = (
                    CreatePlazaSubmissionRequestEvidenceSamplesItem.from_dict(
                        samples_item_data
                    )
                )

                samples.append(samples_item)

        create_plaza_submission_request_evidence = cls(
            kind=kind,
            summary=summary,
            benchmarks=benchmarks,
            samples=samples,
        )

        return create_plaza_submission_request_evidence

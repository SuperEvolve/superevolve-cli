from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.create_plaza_submission_request_evidence_benchmarks_item_driver import (
    CreatePlazaSubmissionRequestEvidenceBenchmarksItemDriver,
)
from ..types import UNSET, Unset

T = TypeVar("T", bound="CreatePlazaSubmissionRequestEvidenceBenchmarksItem")


@_attrs_define
class CreatePlazaSubmissionRequestEvidenceBenchmarksItem:
    """
    Attributes:
        benchmark (str):
        driver (CreatePlazaSubmissionRequestEvidenceBenchmarksItemDriver):
        model (str):
        score (float):
        metric (str | Unset):
        baseline_score (float | Unset):
        run_id (str | Unset):
        report_url (str | Unset): An https link
        notes (str | Unset):
    """

    benchmark: str
    driver: CreatePlazaSubmissionRequestEvidenceBenchmarksItemDriver
    model: str
    score: float
    metric: str | Unset = UNSET
    baseline_score: float | Unset = UNSET
    run_id: str | Unset = UNSET
    report_url: str | Unset = UNSET
    notes: str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        benchmark = self.benchmark

        driver = self.driver.value

        model = self.model

        score = self.score

        metric = self.metric

        baseline_score = self.baseline_score

        run_id = self.run_id

        report_url = self.report_url

        notes = self.notes

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "benchmark": benchmark,
                "driver": driver,
                "model": model,
                "score": score,
            }
        )
        if metric is not UNSET:
            field_dict["metric"] = metric
        if baseline_score is not UNSET:
            field_dict["baseline_score"] = baseline_score
        if run_id is not UNSET:
            field_dict["run_id"] = run_id
        if report_url is not UNSET:
            field_dict["report_url"] = report_url
        if notes is not UNSET:
            field_dict["notes"] = notes

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        benchmark = d.pop("benchmark")

        driver = CreatePlazaSubmissionRequestEvidenceBenchmarksItemDriver(
            d.pop("driver")
        )

        model = d.pop("model")

        score = d.pop("score")

        metric = d.pop("metric", UNSET)

        baseline_score = d.pop("baseline_score", UNSET)

        run_id = d.pop("run_id", UNSET)

        report_url = d.pop("report_url", UNSET)

        notes = d.pop("notes", UNSET)

        create_plaza_submission_request_evidence_benchmarks_item = cls(
            benchmark=benchmark,
            driver=driver,
            model=model,
            score=score,
            metric=metric,
            baseline_score=baseline_score,
            run_id=run_id,
            report_url=report_url,
            notes=notes,
        )

        return create_plaza_submission_request_evidence_benchmarks_item

from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.authoring_job_coverage_report_type_0 import (
        AuthoringJobCoverageReportType0,
    )
    from ..models.authoring_job_edit_failure_type_0 import AuthoringJobEditFailureType0
    from ..models.authoring_job_lead_feedback_type_0 import (
        AuthoringJobLeadFeedbackType0,
    )
    from ..models.authoring_job_quality_item import AuthoringJobQualityItem


T = TypeVar("T", bound="AuthoringJob")


@_attrs_define
class AuthoringJob:
    """
    Attributes:
        workspace_id (str):
        id (str):
        title (str):
        status (str):
        revision (int):
        session_id (None | str):
        updated_at (datetime.datetime):
        error_code (None | str):
        edit_failure (AuthoringJobEditFailureType0 | None):
        lead_feedback (AuthoringJobLeadFeedbackType0 | None):
        coverage_report (AuthoringJobCoverageReportType0 | None):
        quality (list[AuthoringJobQualityItem]): Each round of the quality loop: the static, sandbox, rollout (target
            agent mean at most the job's ceiling, strong above weak) and independent-review gates, null when the round
            stopped before one; code says why a round could not conclude.
        target_count (int):
        ready_count (int):
        passed_count (int):
        failed_count (int):
    """

    workspace_id: str
    id: str
    title: str
    status: str
    revision: int
    session_id: None | str
    updated_at: datetime.datetime
    error_code: None | str
    edit_failure: AuthoringJobEditFailureType0 | None
    lead_feedback: AuthoringJobLeadFeedbackType0 | None
    coverage_report: AuthoringJobCoverageReportType0 | None
    quality: list[AuthoringJobQualityItem]
    target_count: int
    ready_count: int
    passed_count: int
    failed_count: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.authoring_job_coverage_report_type_0 import (
            AuthoringJobCoverageReportType0,
        )
        from ..models.authoring_job_edit_failure_type_0 import (
            AuthoringJobEditFailureType0,
        )
        from ..models.authoring_job_lead_feedback_type_0 import (
            AuthoringJobLeadFeedbackType0,
        )

        workspace_id = self.workspace_id

        id = self.id

        title = self.title

        status = self.status

        revision = self.revision

        session_id: None | str
        session_id = self.session_id

        updated_at = self.updated_at.isoformat()

        error_code: None | str
        error_code = self.error_code

        edit_failure: dict[str, Any] | None
        if isinstance(self.edit_failure, AuthoringJobEditFailureType0):
            edit_failure = self.edit_failure.to_dict()
        else:
            edit_failure = self.edit_failure

        lead_feedback: dict[str, Any] | None
        if isinstance(self.lead_feedback, AuthoringJobLeadFeedbackType0):
            lead_feedback = self.lead_feedback.to_dict()
        else:
            lead_feedback = self.lead_feedback

        coverage_report: dict[str, Any] | None
        if isinstance(self.coverage_report, AuthoringJobCoverageReportType0):
            coverage_report = self.coverage_report.to_dict()
        else:
            coverage_report = self.coverage_report

        quality = []
        for quality_item_data in self.quality:
            quality_item = quality_item_data.to_dict()
            quality.append(quality_item)

        target_count = self.target_count

        ready_count = self.ready_count

        passed_count = self.passed_count

        failed_count = self.failed_count

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "workspace_id": workspace_id,
                "id": id,
                "title": title,
                "status": status,
                "revision": revision,
                "session_id": session_id,
                "updated_at": updated_at,
                "error_code": error_code,
                "edit_failure": edit_failure,
                "lead_feedback": lead_feedback,
                "coverage_report": coverage_report,
                "quality": quality,
                "target_count": target_count,
                "ready_count": ready_count,
                "passed_count": passed_count,
                "failed_count": failed_count,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.authoring_job_coverage_report_type_0 import (
            AuthoringJobCoverageReportType0,
        )
        from ..models.authoring_job_edit_failure_type_0 import (
            AuthoringJobEditFailureType0,
        )
        from ..models.authoring_job_lead_feedback_type_0 import (
            AuthoringJobLeadFeedbackType0,
        )
        from ..models.authoring_job_quality_item import AuthoringJobQualityItem

        d = dict(src_dict)
        workspace_id = d.pop("workspace_id")

        id = d.pop("id")

        title = d.pop("title")

        status = d.pop("status")

        revision = d.pop("revision")

        def _parse_session_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        session_id = _parse_session_id(d.pop("session_id"))

        updated_at = datetime.datetime.fromisoformat(d.pop("updated_at"))

        def _parse_error_code(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        error_code = _parse_error_code(d.pop("error_code"))

        def _parse_edit_failure(data: object) -> AuthoringJobEditFailureType0 | None:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                edit_failure_type_0 = AuthoringJobEditFailureType0.from_dict(data)

                return edit_failure_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(AuthoringJobEditFailureType0 | None, data)

        edit_failure = _parse_edit_failure(d.pop("edit_failure"))

        def _parse_lead_feedback(data: object) -> AuthoringJobLeadFeedbackType0 | None:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                lead_feedback_type_0 = AuthoringJobLeadFeedbackType0.from_dict(data)

                return lead_feedback_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(AuthoringJobLeadFeedbackType0 | None, data)

        lead_feedback = _parse_lead_feedback(d.pop("lead_feedback"))

        def _parse_coverage_report(
            data: object,
        ) -> AuthoringJobCoverageReportType0 | None:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                coverage_report_type_0 = AuthoringJobCoverageReportType0.from_dict(data)

                return coverage_report_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(AuthoringJobCoverageReportType0 | None, data)

        coverage_report = _parse_coverage_report(d.pop("coverage_report"))

        quality = []
        _quality = d.pop("quality")
        for quality_item_data in _quality:
            quality_item = AuthoringJobQualityItem.from_dict(quality_item_data)

            quality.append(quality_item)

        target_count = d.pop("target_count")

        ready_count = d.pop("ready_count")

        passed_count = d.pop("passed_count")

        failed_count = d.pop("failed_count")

        authoring_job = cls(
            workspace_id=workspace_id,
            id=id,
            title=title,
            status=status,
            revision=revision,
            session_id=session_id,
            updated_at=updated_at,
            error_code=error_code,
            edit_failure=edit_failure,
            lead_feedback=lead_feedback,
            coverage_report=coverage_report,
            quality=quality,
            target_count=target_count,
            ready_count=ready_count,
            passed_count=passed_count,
            failed_count=failed_count,
        )

        authoring_job.additional_properties = d
        return authoring_job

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

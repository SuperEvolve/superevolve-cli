from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.plaza_submission_agents_item import PlazaSubmissionAgentsItem
    from ..models.plaza_submission_manifest_error_type_1 import (
        PlazaSubmissionManifestErrorType1,
    )
    from ..models.plaza_submission_primary_evidence_type_0 import (
        PlazaSubmissionPrimaryEvidenceType0,
    )
    from ..models.plaza_submission_review import PlazaSubmissionReview


T = TypeVar("T", bound="PlazaSubmission")


@_attrs_define
class PlazaSubmission:
    """
    Attributes:
        pr_number (int):
        title (str):
        pr_url (str):
        draft (bool):
        author (None | str): The GitHub login that opened the pull request; null when GitHub gives none
        head_ref (str):
        base_ref (str):
        labels (list[str]):
        ci_status (str):
        agent_count (int):
        manifest_error (None | PlazaSubmissionManifestErrorType1): Null when its manifests read. Otherwise the first of
            its first five agent manifests that is not in the registry's format (`manifest_invalid`, naming the line) or
            lacks a field shown here; the submission then shows no agent (`agents` empty, the `primary_*` fields null or
            empty).
        primary_agent_id (None | str):
        primary_title (None | str): The first agent's title_zh, else its title
        primary_driver (None | str):
        primary_categories (list[str]):
        primary_evidence (None | PlazaSubmissionPrimaryEvidenceType0):
        agents (list[PlazaSubmissionAgentsItem]):
        approvals (int):
        changes_requested (int):
        peer_reviews (list[PlazaSubmissionReview]):
        created_at (datetime.datetime):
        updated_at (datetime.datetime):
    """

    pr_number: int
    title: str
    pr_url: str
    draft: bool
    author: None | str
    head_ref: str
    base_ref: str
    labels: list[str]
    ci_status: str
    agent_count: int
    manifest_error: None | PlazaSubmissionManifestErrorType1
    primary_agent_id: None | str
    primary_title: None | str
    primary_driver: None | str
    primary_categories: list[str]
    primary_evidence: None | PlazaSubmissionPrimaryEvidenceType0
    agents: list[PlazaSubmissionAgentsItem]
    approvals: int
    changes_requested: int
    peer_reviews: list[PlazaSubmissionReview]
    created_at: datetime.datetime
    updated_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.plaza_submission_manifest_error_type_1 import (
            PlazaSubmissionManifestErrorType1,
        )
        from ..models.plaza_submission_primary_evidence_type_0 import (
            PlazaSubmissionPrimaryEvidenceType0,
        )

        pr_number = self.pr_number

        title = self.title

        pr_url = self.pr_url

        draft = self.draft

        author: None | str
        author = self.author

        head_ref = self.head_ref

        base_ref = self.base_ref

        labels = self.labels

        ci_status = self.ci_status

        agent_count = self.agent_count

        manifest_error: dict[str, Any] | None
        if isinstance(self.manifest_error, PlazaSubmissionManifestErrorType1):
            manifest_error = self.manifest_error.to_dict()
        else:
            manifest_error = self.manifest_error

        primary_agent_id: None | str
        primary_agent_id = self.primary_agent_id

        primary_title: None | str
        primary_title = self.primary_title

        primary_driver: None | str
        primary_driver = self.primary_driver

        primary_categories = self.primary_categories

        primary_evidence: dict[str, Any] | None
        if isinstance(self.primary_evidence, PlazaSubmissionPrimaryEvidenceType0):
            primary_evidence = self.primary_evidence.to_dict()
        else:
            primary_evidence = self.primary_evidence

        agents = []
        for agents_item_data in self.agents:
            agents_item = agents_item_data.to_dict()
            agents.append(agents_item)

        approvals = self.approvals

        changes_requested = self.changes_requested

        peer_reviews = []
        for peer_reviews_item_data in self.peer_reviews:
            peer_reviews_item = peer_reviews_item_data.to_dict()
            peer_reviews.append(peer_reviews_item)

        created_at = self.created_at.isoformat()

        updated_at = self.updated_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "pr_number": pr_number,
                "title": title,
                "pr_url": pr_url,
                "draft": draft,
                "author": author,
                "head_ref": head_ref,
                "base_ref": base_ref,
                "labels": labels,
                "ci_status": ci_status,
                "agent_count": agent_count,
                "manifest_error": manifest_error,
                "primary_agent_id": primary_agent_id,
                "primary_title": primary_title,
                "primary_driver": primary_driver,
                "primary_categories": primary_categories,
                "primary_evidence": primary_evidence,
                "agents": agents,
                "approvals": approvals,
                "changes_requested": changes_requested,
                "peer_reviews": peer_reviews,
                "created_at": created_at,
                "updated_at": updated_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.plaza_submission_agents_item import PlazaSubmissionAgentsItem
        from ..models.plaza_submission_manifest_error_type_1 import (
            PlazaSubmissionManifestErrorType1,
        )
        from ..models.plaza_submission_primary_evidence_type_0 import (
            PlazaSubmissionPrimaryEvidenceType0,
        )
        from ..models.plaza_submission_review import PlazaSubmissionReview

        d = dict(src_dict)
        pr_number = d.pop("pr_number")

        title = d.pop("title")

        pr_url = d.pop("pr_url")

        draft = d.pop("draft")

        def _parse_author(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        author = _parse_author(d.pop("author"))

        head_ref = d.pop("head_ref")

        base_ref = d.pop("base_ref")

        labels = cast(list[str], d.pop("labels"))

        ci_status = d.pop("ci_status")

        agent_count = d.pop("agent_count")

        def _parse_manifest_error(
            data: object,
        ) -> None | PlazaSubmissionManifestErrorType1:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                manifest_error_type_1 = PlazaSubmissionManifestErrorType1.from_dict(
                    data
                )

                return manifest_error_type_1
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | PlazaSubmissionManifestErrorType1, data)

        manifest_error = _parse_manifest_error(d.pop("manifest_error"))

        def _parse_primary_agent_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        primary_agent_id = _parse_primary_agent_id(d.pop("primary_agent_id"))

        def _parse_primary_title(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        primary_title = _parse_primary_title(d.pop("primary_title"))

        def _parse_primary_driver(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        primary_driver = _parse_primary_driver(d.pop("primary_driver"))

        primary_categories = cast(list[str], d.pop("primary_categories"))

        def _parse_primary_evidence(
            data: object,
        ) -> None | PlazaSubmissionPrimaryEvidenceType0:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                primary_evidence_type_0 = PlazaSubmissionPrimaryEvidenceType0.from_dict(
                    data
                )

                return primary_evidence_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | PlazaSubmissionPrimaryEvidenceType0, data)

        primary_evidence = _parse_primary_evidence(d.pop("primary_evidence"))

        agents = []
        _agents = d.pop("agents")
        for agents_item_data in _agents:
            agents_item = PlazaSubmissionAgentsItem.from_dict(agents_item_data)

            agents.append(agents_item)

        approvals = d.pop("approvals")

        changes_requested = d.pop("changes_requested")

        peer_reviews = []
        _peer_reviews = d.pop("peer_reviews")
        for peer_reviews_item_data in _peer_reviews:
            peer_reviews_item = PlazaSubmissionReview.from_dict(peer_reviews_item_data)

            peer_reviews.append(peer_reviews_item)

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        updated_at = datetime.datetime.fromisoformat(d.pop("updated_at"))

        plaza_submission = cls(
            pr_number=pr_number,
            title=title,
            pr_url=pr_url,
            draft=draft,
            author=author,
            head_ref=head_ref,
            base_ref=base_ref,
            labels=labels,
            ci_status=ci_status,
            agent_count=agent_count,
            manifest_error=manifest_error,
            primary_agent_id=primary_agent_id,
            primary_title=primary_title,
            primary_driver=primary_driver,
            primary_categories=primary_categories,
            primary_evidence=primary_evidence,
            agents=agents,
            approvals=approvals,
            changes_requested=changes_requested,
            peer_reviews=peer_reviews,
            created_at=created_at,
            updated_at=updated_at,
        )

        plaza_submission.additional_properties = d
        return plaza_submission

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

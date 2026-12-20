from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define

from ..models.create_plaza_submission_request_driver import (
    CreatePlazaSubmissionRequestDriver,
)
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.create_plaza_submission_request_evidence import (
        CreatePlazaSubmissionRequestEvidence,
    )
    from ..models.create_plaza_submission_request_upstream import (
        CreatePlazaSubmissionRequestUpstream,
    )


T = TypeVar("T", bound="CreatePlazaSubmissionRequest")


@_attrs_define
class CreatePlazaSubmissionRequest:
    """
    Attributes:
        id (str):
        title (str):
        description (str):
        driver (CreatePlazaSubmissionRequestDriver): The one driver the agent was built with; it becomes the manifest's
            driver
        categories (list[str]):
        upstream (CreatePlazaSubmissionRequestUpstream):
        evidence (CreatePlazaSubmissionRequestEvidence):
        namespace (str | Unset):
        version (str | Unset):
        title_zh (str | Unset):
        tags (list[str] | Unset):
        source_label (str | Unset):
        license_ (str | Unset):
    """

    id: str
    title: str
    description: str
    driver: CreatePlazaSubmissionRequestDriver
    categories: list[str]
    upstream: CreatePlazaSubmissionRequestUpstream
    evidence: CreatePlazaSubmissionRequestEvidence
    namespace: str | Unset = UNSET
    version: str | Unset = UNSET
    title_zh: str | Unset = UNSET
    tags: list[str] | Unset = UNSET
    source_label: str | Unset = UNSET
    license_: str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        title = self.title

        description = self.description

        driver = self.driver.value

        categories = self.categories

        upstream = self.upstream.to_dict()

        evidence = self.evidence.to_dict()

        namespace = self.namespace

        version = self.version

        title_zh = self.title_zh

        tags: list[str] | Unset = UNSET
        if not isinstance(self.tags, Unset):
            tags = self.tags

        source_label = self.source_label

        license_ = self.license_

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
                "title": title,
                "description": description,
                "driver": driver,
                "categories": categories,
                "upstream": upstream,
                "evidence": evidence,
            }
        )
        if namespace is not UNSET:
            field_dict["namespace"] = namespace
        if version is not UNSET:
            field_dict["version"] = version
        if title_zh is not UNSET:
            field_dict["title_zh"] = title_zh
        if tags is not UNSET:
            field_dict["tags"] = tags
        if source_label is not UNSET:
            field_dict["source_label"] = source_label
        if license_ is not UNSET:
            field_dict["license"] = license_

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.create_plaza_submission_request_evidence import (
            CreatePlazaSubmissionRequestEvidence,
        )
        from ..models.create_plaza_submission_request_upstream import (
            CreatePlazaSubmissionRequestUpstream,
        )

        d = dict(src_dict)
        id = d.pop("id")

        title = d.pop("title")

        description = d.pop("description")

        driver = CreatePlazaSubmissionRequestDriver(d.pop("driver"))

        categories = cast(list[str], d.pop("categories"))

        upstream = CreatePlazaSubmissionRequestUpstream.from_dict(d.pop("upstream"))

        evidence = CreatePlazaSubmissionRequestEvidence.from_dict(d.pop("evidence"))

        namespace = d.pop("namespace", UNSET)

        version = d.pop("version", UNSET)

        title_zh = d.pop("title_zh", UNSET)

        tags = cast(list[str], d.pop("tags", UNSET))

        source_label = d.pop("source_label", UNSET)

        license_ = d.pop("license", UNSET)

        create_plaza_submission_request = cls(
            id=id,
            title=title,
            description=description,
            driver=driver,
            categories=categories,
            upstream=upstream,
            evidence=evidence,
            namespace=namespace,
            version=version,
            title_zh=title_zh,
            tags=tags,
            source_label=source_label,
            license_=license_,
        )

        return create_plaza_submission_request

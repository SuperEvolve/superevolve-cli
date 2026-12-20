from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.create_plaza_submission_request_evidence_samples_item_driver import (
    CreatePlazaSubmissionRequestEvidenceSamplesItemDriver,
)
from ..types import UNSET, Unset

T = TypeVar("T", bound="CreatePlazaSubmissionRequestEvidenceSamplesItem")


@_attrs_define
class CreatePlazaSubmissionRequestEvidenceSamplesItem:
    """
    Attributes:
        title (str):
        prompt (str):
        driver (CreatePlazaSubmissionRequestEvidenceSamplesItemDriver):
        model (str):
        output_url (str | Unset): An https link
        output_path (str | Unset): A path inside the upstream repository, without empty, . or .. segments
        preview_url (str | Unset): An https link
        notes (str | Unset):
    """

    title: str
    prompt: str
    driver: CreatePlazaSubmissionRequestEvidenceSamplesItemDriver
    model: str
    output_url: str | Unset = UNSET
    output_path: str | Unset = UNSET
    preview_url: str | Unset = UNSET
    notes: str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        title = self.title

        prompt = self.prompt

        driver = self.driver.value

        model = self.model

        output_url = self.output_url

        output_path = self.output_path

        preview_url = self.preview_url

        notes = self.notes

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "title": title,
                "prompt": prompt,
                "driver": driver,
                "model": model,
            }
        )
        if output_url is not UNSET:
            field_dict["output_url"] = output_url
        if output_path is not UNSET:
            field_dict["output_path"] = output_path
        if preview_url is not UNSET:
            field_dict["preview_url"] = preview_url
        if notes is not UNSET:
            field_dict["notes"] = notes

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        title = d.pop("title")

        prompt = d.pop("prompt")

        driver = CreatePlazaSubmissionRequestEvidenceSamplesItemDriver(d.pop("driver"))

        model = d.pop("model")

        output_url = d.pop("output_url", UNSET)

        output_path = d.pop("output_path", UNSET)

        preview_url = d.pop("preview_url", UNSET)

        notes = d.pop("notes", UNSET)

        create_plaza_submission_request_evidence_samples_item = cls(
            title=title,
            prompt=prompt,
            driver=driver,
            model=model,
            output_url=output_url,
            output_path=output_path,
            preview_url=preview_url,
            notes=notes,
        )

        return create_plaza_submission_request_evidence_samples_item

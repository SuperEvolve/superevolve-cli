from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="CreatePlazaSubmissionResponse")


@_attrs_define
class CreatePlazaSubmissionResponse:
    """
    Attributes:
        repo (str):
        pr_number (int):
        pr_url (str):
        manifest_path (str):
        manifest_toml (str):
        pr_title (str):
        pr_body (str):
    """

    repo: str
    pr_number: int
    pr_url: str
    manifest_path: str
    manifest_toml: str
    pr_title: str
    pr_body: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        repo = self.repo

        pr_number = self.pr_number

        pr_url = self.pr_url

        manifest_path = self.manifest_path

        manifest_toml = self.manifest_toml

        pr_title = self.pr_title

        pr_body = self.pr_body

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "repo": repo,
                "pr_number": pr_number,
                "pr_url": pr_url,
                "manifest_path": manifest_path,
                "manifest_toml": manifest_toml,
                "pr_title": pr_title,
                "pr_body": pr_body,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        repo = d.pop("repo")

        pr_number = d.pop("pr_number")

        pr_url = d.pop("pr_url")

        manifest_path = d.pop("manifest_path")

        manifest_toml = d.pop("manifest_toml")

        pr_title = d.pop("pr_title")

        pr_body = d.pop("pr_body")

        create_plaza_submission_response = cls(
            repo=repo,
            pr_number=pr_number,
            pr_url=pr_url,
            manifest_path=manifest_path,
            manifest_toml=manifest_toml,
            pr_title=pr_title,
            pr_body=pr_body,
        )

        create_plaza_submission_response.additional_properties = d
        return create_plaza_submission_response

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

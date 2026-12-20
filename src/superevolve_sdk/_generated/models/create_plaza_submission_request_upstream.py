from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.create_plaza_submission_request_upstream_visibility import (
    CreatePlazaSubmissionRequestUpstreamVisibility,
)
from ..types import UNSET, Unset

T = TypeVar("T", bound="CreatePlazaSubmissionRequestUpstream")


@_attrs_define
class CreatePlazaSubmissionRequestUpstream:
    """
    Attributes:
        repo (str):
        ref (str):
        commit (str):
        visibility (CreatePlazaSubmissionRequestUpstreamVisibility | Unset):
        subpath (str | Unset):
    """

    repo: str
    ref: str
    commit: str
    visibility: CreatePlazaSubmissionRequestUpstreamVisibility | Unset = UNSET
    subpath: str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        repo = self.repo

        ref = self.ref

        commit = self.commit

        visibility: str | Unset = UNSET
        if not isinstance(self.visibility, Unset):
            visibility = self.visibility.value

        subpath = self.subpath

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "repo": repo,
                "ref": ref,
                "commit": commit,
            }
        )
        if visibility is not UNSET:
            field_dict["visibility"] = visibility
        if subpath is not UNSET:
            field_dict["subpath"] = subpath

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        repo = d.pop("repo")

        ref = d.pop("ref")

        commit = d.pop("commit")

        _visibility = d.pop("visibility", UNSET)
        visibility: CreatePlazaSubmissionRequestUpstreamVisibility | Unset
        if isinstance(_visibility, Unset):
            visibility = UNSET
        else:
            visibility = CreatePlazaSubmissionRequestUpstreamVisibility(_visibility)

        subpath = d.pop("subpath", UNSET)

        create_plaza_submission_request_upstream = cls(
            repo=repo,
            ref=ref,
            commit=commit,
            visibility=visibility,
            subpath=subpath,
        )

        return create_plaza_submission_request_upstream

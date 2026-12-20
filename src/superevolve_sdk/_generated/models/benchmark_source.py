from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define

T = TypeVar("T", bound="BenchmarkSource")


@_attrs_define
class BenchmarkSource:
    """The Git place a version was imported from, as its uploader stated it (for a preset the plaza registry, for a
    workspace's dataset the client that uploaded it, `source_repo`, `source_ref`, `source_subpath` and `commit_sha` of
    `BeginDatasetUploadRequest`). The service neither fetches nor checks it: it is not a verified provenance.

        Attributes:
            repo (str):
            ref (None | str):
            commit (None | str): The version's `commit_sha`.
            subpath (str): The directory in the repository, `.` for its root.
    """

    repo: str
    ref: None | str
    commit: None | str
    subpath: str

    def to_dict(self) -> dict[str, Any]:
        repo = self.repo

        ref: None | str
        ref = self.ref

        commit: None | str
        commit = self.commit

        subpath = self.subpath

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "repo": repo,
                "ref": ref,
                "commit": commit,
                "subpath": subpath,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        repo = d.pop("repo")

        def _parse_ref(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        ref = _parse_ref(d.pop("ref"))

        def _parse_commit(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        commit = _parse_commit(d.pop("commit"))

        subpath = d.pop("subpath")

        benchmark_source = cls(
            repo=repo,
            ref=ref,
            commit=commit,
            subpath=subpath,
        )

        return benchmark_source

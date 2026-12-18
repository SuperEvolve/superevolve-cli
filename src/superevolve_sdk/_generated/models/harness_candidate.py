from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.harness_candidate_files_item import HarnessCandidateFilesItem


T = TypeVar("T", bound="HarnessCandidate")


@_attrs_define
class HarnessCandidate:
    """
    Attributes:
        candidate_id (str):
        sha256 (str):
        detected_agent (str): The agent the files mark; `unknown` when none does (`custom` only by .superevolve-
            runtime/spec.json).
        mounted_at (str):
        file_count (int | Unset):
        top_level (list[str] | Unset):
        files (list[HarnessCandidateFilesItem] | Unset):
    """

    candidate_id: str
    sha256: str
    detected_agent: str
    mounted_at: str
    file_count: int | Unset = UNSET
    top_level: list[str] | Unset = UNSET
    files: list[HarnessCandidateFilesItem] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        candidate_id = self.candidate_id

        sha256 = self.sha256

        detected_agent = self.detected_agent

        mounted_at = self.mounted_at

        file_count = self.file_count

        top_level: list[str] | Unset = UNSET
        if not isinstance(self.top_level, Unset):
            top_level = self.top_level

        files: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.files, Unset):
            files = []
            for files_item_data in self.files:
                files_item = files_item_data.to_dict()
                files.append(files_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "candidate_id": candidate_id,
                "sha256": sha256,
                "detected_agent": detected_agent,
                "mounted_at": mounted_at,
            }
        )
        if file_count is not UNSET:
            field_dict["file_count"] = file_count
        if top_level is not UNSET:
            field_dict["top_level"] = top_level
        if files is not UNSET:
            field_dict["files"] = files

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.harness_candidate_files_item import HarnessCandidateFilesItem

        d = dict(src_dict)
        candidate_id = d.pop("candidate_id")

        sha256 = d.pop("sha256")

        detected_agent = d.pop("detected_agent")

        mounted_at = d.pop("mounted_at")

        file_count = d.pop("file_count", UNSET)

        top_level = cast(list[str], d.pop("top_level", UNSET))

        _files = d.pop("files", UNSET)
        files: list[HarnessCandidateFilesItem] | Unset = UNSET
        if _files is not UNSET:
            files = []
            for files_item_data in _files:
                files_item = HarnessCandidateFilesItem.from_dict(files_item_data)

                files.append(files_item)

        harness_candidate = cls(
            candidate_id=candidate_id,
            sha256=sha256,
            detected_agent=detected_agent,
            mounted_at=mounted_at,
            file_count=file_count,
            top_level=top_level,
            files=files,
        )

        harness_candidate.additional_properties = d
        return harness_candidate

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

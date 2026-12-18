from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.published_session_file import PublishedSessionFile
    from ..models.session_repository import SessionRepository


T = TypeVar("T", bound="ListSessionFilesResponse200")


@_attrs_define
class ListSessionFilesResponse200:
    """
    Attributes:
        files (list[PublishedSessionFile]):
        repositories (list[SessionRepository] | Unset): The cloned repositories, by root and then by path; absent from a
            service that does not tell them.
    """

    files: list[PublishedSessionFile]
    repositories: list[SessionRepository] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        files = []
        for files_item_data in self.files:
            files_item = files_item_data.to_dict()
            files.append(files_item)

        repositories: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.repositories, Unset):
            repositories = []
            for repositories_item_data in self.repositories:
                repositories_item = repositories_item_data.to_dict()
                repositories.append(repositories_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "files": files,
            }
        )
        if repositories is not UNSET:
            field_dict["repositories"] = repositories

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.published_session_file import PublishedSessionFile
        from ..models.session_repository import SessionRepository

        d = dict(src_dict)
        files = []
        _files = d.pop("files")
        for files_item_data in _files:
            files_item = PublishedSessionFile.from_dict(files_item_data)

            files.append(files_item)

        _repositories = d.pop("repositories", UNSET)
        repositories: list[SessionRepository] | Unset = UNSET
        if _repositories is not UNSET:
            repositories = []
            for repositories_item_data in _repositories:
                repositories_item = SessionRepository.from_dict(repositories_item_data)

                repositories.append(repositories_item)

        list_session_files_response_200 = cls(
            files=files,
            repositories=repositories,
        )

        list_session_files_response_200.additional_properties = d
        return list_session_files_response_200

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

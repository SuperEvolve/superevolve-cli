from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="DraftsPublishedType0")


@_attrs_define
class DraftsPublishedType0:
    """What the drafts were last published as (publishDrafts); null when they never were. The drafts stay after a publish,
    to be changed and published again.

        Attributes:
            upload_id (str): The upload, read with getDatasetUpload (its error when it failed).
            state (str):
            version (int | None): The version it registered; null until the upload is ready, or once that version is
                deleted.
    """

    upload_id: str
    state: str
    version: int | None
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        upload_id = self.upload_id

        state = self.state

        version: int | None
        version = self.version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "upload_id": upload_id,
                "state": state,
                "version": version,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        upload_id = d.pop("upload_id")

        state = d.pop("state")

        def _parse_version(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        version = _parse_version(d.pop("version"))

        drafts_published_type_0 = cls(
            upload_id=upload_id,
            state=state,
            version=version,
        )

        drafts_published_type_0.additional_properties = d
        return drafts_published_type_0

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

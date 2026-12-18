from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.dataset_version import DatasetVersion
    from ..models.invalid_task import InvalidTask


T = TypeVar("T", bound="DatasetUpload")


@_attrs_define
class DatasetUpload:
    """
    Attributes:
        state (str):
        upload_id (str | Unset):
        name (str | Unset):
        size (int | Unset):
        sha256 (str | Unset):
        part_size (int | Unset):
        parts (int | Unset):
        received (list[int] | Unset): The parts already here, while uploading.
        error (str | Unset): Why it failed.
        error_code (str | Unset):
        invalid_tasks (list[InvalidTask] | Unset):
        result (DatasetVersion | Unset):
        already_registered (bool | Unset): The content was already this version; nothing new was registered.
    """

    state: str
    upload_id: str | Unset = UNSET
    name: str | Unset = UNSET
    size: int | Unset = UNSET
    sha256: str | Unset = UNSET
    part_size: int | Unset = UNSET
    parts: int | Unset = UNSET
    received: list[int] | Unset = UNSET
    error: str | Unset = UNSET
    error_code: str | Unset = UNSET
    invalid_tasks: list[InvalidTask] | Unset = UNSET
    result: DatasetVersion | Unset = UNSET
    already_registered: bool | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        state = self.state

        upload_id = self.upload_id

        name = self.name

        size = self.size

        sha256 = self.sha256

        part_size = self.part_size

        parts = self.parts

        received: list[int] | Unset = UNSET
        if not isinstance(self.received, Unset):
            received = self.received

        error = self.error

        error_code = self.error_code

        invalid_tasks: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.invalid_tasks, Unset):
            invalid_tasks = []
            for invalid_tasks_item_data in self.invalid_tasks:
                invalid_tasks_item = invalid_tasks_item_data.to_dict()
                invalid_tasks.append(invalid_tasks_item)

        result: dict[str, Any] | Unset = UNSET
        if not isinstance(self.result, Unset):
            result = self.result.to_dict()

        already_registered = self.already_registered

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "state": state,
            }
        )
        if upload_id is not UNSET:
            field_dict["upload_id"] = upload_id
        if name is not UNSET:
            field_dict["name"] = name
        if size is not UNSET:
            field_dict["size"] = size
        if sha256 is not UNSET:
            field_dict["sha256"] = sha256
        if part_size is not UNSET:
            field_dict["part_size"] = part_size
        if parts is not UNSET:
            field_dict["parts"] = parts
        if received is not UNSET:
            field_dict["received"] = received
        if error is not UNSET:
            field_dict["error"] = error
        if error_code is not UNSET:
            field_dict["error_code"] = error_code
        if invalid_tasks is not UNSET:
            field_dict["invalid_tasks"] = invalid_tasks
        if result is not UNSET:
            field_dict["result"] = result
        if already_registered is not UNSET:
            field_dict["already_registered"] = already_registered

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.dataset_version import DatasetVersion
        from ..models.invalid_task import InvalidTask

        d = dict(src_dict)
        state = d.pop("state")

        upload_id = d.pop("upload_id", UNSET)

        name = d.pop("name", UNSET)

        size = d.pop("size", UNSET)

        sha256 = d.pop("sha256", UNSET)

        part_size = d.pop("part_size", UNSET)

        parts = d.pop("parts", UNSET)

        received = cast(list[int], d.pop("received", UNSET))

        error = d.pop("error", UNSET)

        error_code = d.pop("error_code", UNSET)

        _invalid_tasks = d.pop("invalid_tasks", UNSET)
        invalid_tasks: list[InvalidTask] | Unset = UNSET
        if _invalid_tasks is not UNSET:
            invalid_tasks = []
            for invalid_tasks_item_data in _invalid_tasks:
                invalid_tasks_item = InvalidTask.from_dict(invalid_tasks_item_data)

                invalid_tasks.append(invalid_tasks_item)

        _result = d.pop("result", UNSET)
        result: DatasetVersion | Unset
        if isinstance(_result, Unset):
            result = UNSET
        else:
            result = DatasetVersion.from_dict(_result)

        already_registered = d.pop("already_registered", UNSET)

        dataset_upload = cls(
            state=state,
            upload_id=upload_id,
            name=name,
            size=size,
            sha256=sha256,
            part_size=part_size,
            parts=parts,
            received=received,
            error=error,
            error_code=error_code,
            invalid_tasks=invalid_tasks,
            result=result,
            already_registered=already_registered,
        )

        dataset_upload.additional_properties = d
        return dataset_upload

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

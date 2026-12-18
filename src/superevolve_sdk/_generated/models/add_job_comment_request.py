from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define

from ..models.add_job_comment_request_severity import AddJobCommentRequestSeverity
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.material_attachment import MaterialAttachment


T = TypeVar("T", bound="AddJobCommentRequest")


@_attrs_define
class AddJobCommentRequest:
    """
    Attributes:
        content (str):
        task_id (None | str | Unset):
        severity (AddJobCommentRequestSeverity | Unset):
        immediate (bool | Unset):
        materials (list[MaterialAttachment] | Unset):
    """

    content: str
    task_id: None | str | Unset = UNSET
    severity: AddJobCommentRequestSeverity | Unset = UNSET
    immediate: bool | Unset = UNSET
    materials: list[MaterialAttachment] | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        content = self.content

        task_id: None | str | Unset
        if isinstance(self.task_id, Unset):
            task_id = UNSET
        else:
            task_id = self.task_id

        severity: str | Unset = UNSET
        if not isinstance(self.severity, Unset):
            severity = self.severity.value

        immediate = self.immediate

        materials: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.materials, Unset):
            materials = []
            for materials_item_data in self.materials:
                materials_item = materials_item_data.to_dict()
                materials.append(materials_item)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "content": content,
            }
        )
        if task_id is not UNSET:
            field_dict["task_id"] = task_id
        if severity is not UNSET:
            field_dict["severity"] = severity
        if immediate is not UNSET:
            field_dict["immediate"] = immediate
        if materials is not UNSET:
            field_dict["materials"] = materials

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.material_attachment import MaterialAttachment

        d = dict(src_dict)
        content = d.pop("content")

        def _parse_task_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        task_id = _parse_task_id(d.pop("task_id", UNSET))

        _severity = d.pop("severity", UNSET)
        severity: AddJobCommentRequestSeverity | Unset
        if isinstance(_severity, Unset):
            severity = UNSET
        else:
            severity = AddJobCommentRequestSeverity(_severity)

        immediate = d.pop("immediate", UNSET)

        _materials = d.pop("materials", UNSET)
        materials: list[MaterialAttachment] | Unset = UNSET
        if _materials is not UNSET:
            materials = []
            for materials_item_data in _materials:
                materials_item = MaterialAttachment.from_dict(materials_item_data)

                materials.append(materials_item)

        add_job_comment_request = cls(
            content=content,
            task_id=task_id,
            severity=severity,
            immediate=immediate,
            materials=materials,
        )

        return add_job_comment_request

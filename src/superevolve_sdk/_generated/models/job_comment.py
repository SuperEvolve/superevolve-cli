from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="JobComment")


@_attrs_define
class JobComment:
    """AutoBench's comment, as it answers it.

    Attributes:
        id (str):
        source (str):
        scope (str):
        task_id (None | str):
        author (str):
        content (str): A person's words; an automatic rework after a failed check reads `Automatic task check failed`.
        severity (str):
        queue_status (str):
        resolved (bool):
        resolution (None | str): The authoring agent's reply on how it resolved a person's comment; null until then, and
            for an automatic one.
        created_at (datetime.datetime):
        resolved_in_revision (int | None | Unset):
        resolved_at (datetime.datetime | None | Unset):
    """

    id: str
    source: str
    scope: str
    task_id: None | str
    author: str
    content: str
    severity: str
    queue_status: str
    resolved: bool
    resolution: None | str
    created_at: datetime.datetime
    resolved_in_revision: int | None | Unset = UNSET
    resolved_at: datetime.datetime | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        source = self.source

        scope = self.scope

        task_id: None | str
        task_id = self.task_id

        author = self.author

        content = self.content

        severity = self.severity

        queue_status = self.queue_status

        resolved = self.resolved

        resolution: None | str
        resolution = self.resolution

        created_at = self.created_at.isoformat()

        resolved_in_revision: int | None | Unset
        if isinstance(self.resolved_in_revision, Unset):
            resolved_in_revision = UNSET
        else:
            resolved_in_revision = self.resolved_in_revision

        resolved_at: None | str | Unset
        if isinstance(self.resolved_at, Unset):
            resolved_at = UNSET
        elif isinstance(self.resolved_at, datetime.datetime):
            resolved_at = self.resolved_at.isoformat()
        else:
            resolved_at = self.resolved_at

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "source": source,
                "scope": scope,
                "task_id": task_id,
                "author": author,
                "content": content,
                "severity": severity,
                "queue_status": queue_status,
                "resolved": resolved,
                "resolution": resolution,
                "created_at": created_at,
            }
        )
        if resolved_in_revision is not UNSET:
            field_dict["resolved_in_revision"] = resolved_in_revision
        if resolved_at is not UNSET:
            field_dict["resolved_at"] = resolved_at

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = d.pop("id")

        source = d.pop("source")

        scope = d.pop("scope")

        def _parse_task_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        task_id = _parse_task_id(d.pop("task_id"))

        author = d.pop("author")

        content = d.pop("content")

        severity = d.pop("severity")

        queue_status = d.pop("queue_status")

        resolved = d.pop("resolved")

        def _parse_resolution(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        resolution = _parse_resolution(d.pop("resolution"))

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        def _parse_resolved_in_revision(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        resolved_in_revision = _parse_resolved_in_revision(
            d.pop("resolved_in_revision", UNSET)
        )

        def _parse_resolved_at(data: object) -> datetime.datetime | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                resolved_at_type_0 = datetime.datetime.fromisoformat(data)

                return resolved_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None | Unset, data)

        resolved_at = _parse_resolved_at(d.pop("resolved_at", UNSET))

        job_comment = cls(
            id=id,
            source=source,
            scope=scope,
            task_id=task_id,
            author=author,
            content=content,
            severity=severity,
            queue_status=queue_status,
            resolved=resolved,
            resolution=resolution,
            created_at=created_at,
            resolved_in_revision=resolved_in_revision,
            resolved_at=resolved_at,
        )

        job_comment.additional_properties = d
        return job_comment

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

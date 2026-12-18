from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.draft_task import DraftTask
    from ..models.drafts_auto_split_type_0 import DraftsAutoSplitType0
    from ..models.drafts_published_type_0 import DraftsPublishedType0


T = TypeVar("T", bound="Drafts")


@_attrs_define
class Drafts:
    """An authoring job's drafts, and what they publish as.

    Attributes:
        workspace_id (str):
        metric_script_sha256 (None | str):
        job_id (str):
        name (str): The dataset they publish a version of.
        description (str):
        runtime (None | str): The runtime the tasks run on; null for the default.
        auto_split (DraftsAutoSplitType0 | None): The ratios new tasks are split by, as beginDatasetUpload takes them
            (seed and stratify filled in); null for the default split.
        base_version (int | None): The version of the dataset the drafts are based on; null for a new dataset. They are
            published only while it is still the latest (or, for a new dataset, while the name has none); a version their
            publish registers becomes it.
        created_by (str): Who the job is for, `user:<id>` or `api_key:<id>`, as the service that runs it says.
        created_at (datetime.datetime):
        updated_at (datetime.datetime): When the drafts or one of their tasks last changed.
        published (DraftsPublishedType0 | None): What the drafts were last published as (publishDrafts); null when they
            never were. The drafts stay after a publish, to be changed and published again.
        tasks (list[DraftTask]): By task id.
    """

    workspace_id: str
    metric_script_sha256: None | str
    job_id: str
    name: str
    description: str
    runtime: None | str
    auto_split: DraftsAutoSplitType0 | None
    base_version: int | None
    created_by: str
    created_at: datetime.datetime
    updated_at: datetime.datetime
    published: DraftsPublishedType0 | None
    tasks: list[DraftTask]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.drafts_auto_split_type_0 import DraftsAutoSplitType0
        from ..models.drafts_published_type_0 import DraftsPublishedType0

        workspace_id = self.workspace_id

        metric_script_sha256: None | str
        metric_script_sha256 = self.metric_script_sha256

        job_id = self.job_id

        name = self.name

        description = self.description

        runtime: None | str
        runtime = self.runtime

        auto_split: dict[str, Any] | None
        if isinstance(self.auto_split, DraftsAutoSplitType0):
            auto_split = self.auto_split.to_dict()
        else:
            auto_split = self.auto_split

        base_version: int | None
        base_version = self.base_version

        created_by = self.created_by

        created_at = self.created_at.isoformat()

        updated_at = self.updated_at.isoformat()

        published: dict[str, Any] | None
        if isinstance(self.published, DraftsPublishedType0):
            published = self.published.to_dict()
        else:
            published = self.published

        tasks = []
        for tasks_item_data in self.tasks:
            tasks_item = tasks_item_data.to_dict()
            tasks.append(tasks_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "workspace_id": workspace_id,
                "metric_script_sha256": metric_script_sha256,
                "job_id": job_id,
                "name": name,
                "description": description,
                "runtime": runtime,
                "auto_split": auto_split,
                "base_version": base_version,
                "created_by": created_by,
                "created_at": created_at,
                "updated_at": updated_at,
                "published": published,
                "tasks": tasks,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.draft_task import DraftTask
        from ..models.drafts_auto_split_type_0 import DraftsAutoSplitType0
        from ..models.drafts_published_type_0 import DraftsPublishedType0

        d = dict(src_dict)
        workspace_id = d.pop("workspace_id")

        def _parse_metric_script_sha256(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        metric_script_sha256 = _parse_metric_script_sha256(
            d.pop("metric_script_sha256")
        )

        job_id = d.pop("job_id")

        name = d.pop("name")

        description = d.pop("description")

        def _parse_runtime(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        runtime = _parse_runtime(d.pop("runtime"))

        def _parse_auto_split(data: object) -> DraftsAutoSplitType0 | None:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                auto_split_type_0 = DraftsAutoSplitType0.from_dict(data)

                return auto_split_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(DraftsAutoSplitType0 | None, data)

        auto_split = _parse_auto_split(d.pop("auto_split"))

        def _parse_base_version(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        base_version = _parse_base_version(d.pop("base_version"))

        created_by = d.pop("created_by")

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        updated_at = datetime.datetime.fromisoformat(d.pop("updated_at"))

        def _parse_published(data: object) -> DraftsPublishedType0 | None:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                published_type_0 = DraftsPublishedType0.from_dict(data)

                return published_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(DraftsPublishedType0 | None, data)

        published = _parse_published(d.pop("published"))

        tasks = []
        _tasks = d.pop("tasks")
        for tasks_item_data in _tasks:
            tasks_item = DraftTask.from_dict(tasks_item_data)

            tasks.append(tasks_item)

        drafts = cls(
            workspace_id=workspace_id,
            metric_script_sha256=metric_script_sha256,
            job_id=job_id,
            name=name,
            description=description,
            runtime=runtime,
            auto_split=auto_split,
            base_version=base_version,
            created_by=created_by,
            created_at=created_at,
            updated_at=updated_at,
            published=published,
            tasks=tasks,
        )

        drafts.additional_properties = d
        return drafts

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

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.create_authoring_job_request_auto_split_type_0 import (
        CreateAuthoringJobRequestAutoSplitType0,
    )
    from ..models.create_authoring_job_request_target_type_0 import (
        CreateAuthoringJobRequestTargetType0,
    )
    from ..models.material_attachment import MaterialAttachment


T = TypeVar("T", bound="CreateAuthoringJobRequest")


@_attrs_define
class CreateAuthoringJobRequest:
    """
    Attributes:
        driver (str):
        title (str | Unset):
        requirements (str | Unset):
        materials (list[MaterialAttachment] | Unset):
        context_id (None | str | Unset):
        model (None | str | Unset):
        total_count (int | Unset):
        max_concurrency (int | Unset):
        plan_timeout_sec (float | Unset):
        author_timeout_sec (float | Unset):
        evolve_timeout_sec (float | Unset):
        feedback_debounce_sec (float | Unset):
        dataset_name (None | str | Unset):
        base_version (int | None | Unset):
        runtime (None | str | Unset):
        description (None | str | Unset):
        auto_split (CreateAuthoringJobRequestAutoSplitType0 | None | Unset):
        auto_verify_sandbox (bool | Unset):
        target (CreateAuthoringJobRequestTargetType0 | None | Unset):
        quality_rounds (int | Unset):
        max_target_score (float | Unset):
    """

    driver: str
    title: str | Unset = UNSET
    requirements: str | Unset = UNSET
    materials: list[MaterialAttachment] | Unset = UNSET
    context_id: None | str | Unset = UNSET
    model: None | str | Unset = UNSET
    total_count: int | Unset = UNSET
    max_concurrency: int | Unset = UNSET
    plan_timeout_sec: float | Unset = UNSET
    author_timeout_sec: float | Unset = UNSET
    evolve_timeout_sec: float | Unset = UNSET
    feedback_debounce_sec: float | Unset = UNSET
    dataset_name: None | str | Unset = UNSET
    base_version: int | None | Unset = UNSET
    runtime: None | str | Unset = UNSET
    description: None | str | Unset = UNSET
    auto_split: CreateAuthoringJobRequestAutoSplitType0 | None | Unset = UNSET
    auto_verify_sandbox: bool | Unset = UNSET
    target: CreateAuthoringJobRequestTargetType0 | None | Unset = UNSET
    quality_rounds: int | Unset = UNSET
    max_target_score: float | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        from ..models.create_authoring_job_request_auto_split_type_0 import (
            CreateAuthoringJobRequestAutoSplitType0,
        )
        from ..models.create_authoring_job_request_target_type_0 import (
            CreateAuthoringJobRequestTargetType0,
        )

        driver = self.driver

        title = self.title

        requirements = self.requirements

        materials: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.materials, Unset):
            materials = []
            for materials_item_data in self.materials:
                materials_item = materials_item_data.to_dict()
                materials.append(materials_item)

        context_id: None | str | Unset
        if isinstance(self.context_id, Unset):
            context_id = UNSET
        else:
            context_id = self.context_id

        model: None | str | Unset
        if isinstance(self.model, Unset):
            model = UNSET
        else:
            model = self.model

        total_count = self.total_count

        max_concurrency = self.max_concurrency

        plan_timeout_sec = self.plan_timeout_sec

        author_timeout_sec = self.author_timeout_sec

        evolve_timeout_sec = self.evolve_timeout_sec

        feedback_debounce_sec = self.feedback_debounce_sec

        dataset_name: None | str | Unset
        if isinstance(self.dataset_name, Unset):
            dataset_name = UNSET
        else:
            dataset_name = self.dataset_name

        base_version: int | None | Unset
        if isinstance(self.base_version, Unset):
            base_version = UNSET
        else:
            base_version = self.base_version

        runtime: None | str | Unset
        if isinstance(self.runtime, Unset):
            runtime = UNSET
        else:
            runtime = self.runtime

        description: None | str | Unset
        if isinstance(self.description, Unset):
            description = UNSET
        else:
            description = self.description

        auto_split: dict[str, Any] | None | Unset
        if isinstance(self.auto_split, Unset):
            auto_split = UNSET
        elif isinstance(self.auto_split, CreateAuthoringJobRequestAutoSplitType0):
            auto_split = self.auto_split.to_dict()
        else:
            auto_split = self.auto_split

        auto_verify_sandbox = self.auto_verify_sandbox

        target: dict[str, Any] | None | Unset
        if isinstance(self.target, Unset):
            target = UNSET
        elif isinstance(self.target, CreateAuthoringJobRequestTargetType0):
            target = self.target.to_dict()
        else:
            target = self.target

        quality_rounds = self.quality_rounds

        max_target_score = self.max_target_score

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "driver": driver,
            }
        )
        if title is not UNSET:
            field_dict["title"] = title
        if requirements is not UNSET:
            field_dict["requirements"] = requirements
        if materials is not UNSET:
            field_dict["materials"] = materials
        if context_id is not UNSET:
            field_dict["context_id"] = context_id
        if model is not UNSET:
            field_dict["model"] = model
        if total_count is not UNSET:
            field_dict["total_count"] = total_count
        if max_concurrency is not UNSET:
            field_dict["max_concurrency"] = max_concurrency
        if plan_timeout_sec is not UNSET:
            field_dict["plan_timeout_sec"] = plan_timeout_sec
        if author_timeout_sec is not UNSET:
            field_dict["author_timeout_sec"] = author_timeout_sec
        if evolve_timeout_sec is not UNSET:
            field_dict["evolve_timeout_sec"] = evolve_timeout_sec
        if feedback_debounce_sec is not UNSET:
            field_dict["feedback_debounce_sec"] = feedback_debounce_sec
        if dataset_name is not UNSET:
            field_dict["dataset_name"] = dataset_name
        if base_version is not UNSET:
            field_dict["base_version"] = base_version
        if runtime is not UNSET:
            field_dict["runtime"] = runtime
        if description is not UNSET:
            field_dict["description"] = description
        if auto_split is not UNSET:
            field_dict["auto_split"] = auto_split
        if auto_verify_sandbox is not UNSET:
            field_dict["auto_verify_sandbox"] = auto_verify_sandbox
        if target is not UNSET:
            field_dict["target"] = target
        if quality_rounds is not UNSET:
            field_dict["quality_rounds"] = quality_rounds
        if max_target_score is not UNSET:
            field_dict["max_target_score"] = max_target_score

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.create_authoring_job_request_auto_split_type_0 import (
            CreateAuthoringJobRequestAutoSplitType0,
        )
        from ..models.create_authoring_job_request_target_type_0 import (
            CreateAuthoringJobRequestTargetType0,
        )
        from ..models.material_attachment import MaterialAttachment

        d = dict(src_dict)
        driver = d.pop("driver")

        title = d.pop("title", UNSET)

        requirements = d.pop("requirements", UNSET)

        _materials = d.pop("materials", UNSET)
        materials: list[MaterialAttachment] | Unset = UNSET
        if _materials is not UNSET:
            materials = []
            for materials_item_data in _materials:
                materials_item = MaterialAttachment.from_dict(materials_item_data)

                materials.append(materials_item)

        def _parse_context_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        context_id = _parse_context_id(d.pop("context_id", UNSET))

        def _parse_model(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        model = _parse_model(d.pop("model", UNSET))

        total_count = d.pop("total_count", UNSET)

        max_concurrency = d.pop("max_concurrency", UNSET)

        plan_timeout_sec = d.pop("plan_timeout_sec", UNSET)

        author_timeout_sec = d.pop("author_timeout_sec", UNSET)

        evolve_timeout_sec = d.pop("evolve_timeout_sec", UNSET)

        feedback_debounce_sec = d.pop("feedback_debounce_sec", UNSET)

        def _parse_dataset_name(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        dataset_name = _parse_dataset_name(d.pop("dataset_name", UNSET))

        def _parse_base_version(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        base_version = _parse_base_version(d.pop("base_version", UNSET))

        def _parse_runtime(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        runtime = _parse_runtime(d.pop("runtime", UNSET))

        def _parse_description(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        description = _parse_description(d.pop("description", UNSET))

        def _parse_auto_split(
            data: object,
        ) -> CreateAuthoringJobRequestAutoSplitType0 | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                auto_split_type_0 = CreateAuthoringJobRequestAutoSplitType0.from_dict(
                    data
                )

                return auto_split_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(CreateAuthoringJobRequestAutoSplitType0 | None | Unset, data)

        auto_split = _parse_auto_split(d.pop("auto_split", UNSET))

        auto_verify_sandbox = d.pop("auto_verify_sandbox", UNSET)

        def _parse_target(
            data: object,
        ) -> CreateAuthoringJobRequestTargetType0 | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                target_type_0 = CreateAuthoringJobRequestTargetType0.from_dict(data)

                return target_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(CreateAuthoringJobRequestTargetType0 | None | Unset, data)

        target = _parse_target(d.pop("target", UNSET))

        quality_rounds = d.pop("quality_rounds", UNSET)

        max_target_score = d.pop("max_target_score", UNSET)

        create_authoring_job_request = cls(
            driver=driver,
            title=title,
            requirements=requirements,
            materials=materials,
            context_id=context_id,
            model=model,
            total_count=total_count,
            max_concurrency=max_concurrency,
            plan_timeout_sec=plan_timeout_sec,
            author_timeout_sec=author_timeout_sec,
            evolve_timeout_sec=evolve_timeout_sec,
            feedback_debounce_sec=feedback_debounce_sec,
            dataset_name=dataset_name,
            base_version=base_version,
            runtime=runtime,
            description=description,
            auto_split=auto_split,
            auto_verify_sandbox=auto_verify_sandbox,
            target=target,
            quality_rounds=quality_rounds,
            max_target_score=max_target_score,
        )

        return create_authoring_job_request

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.begin_dataset_upload_request_auto_split_type_0_ratios import (
        BeginDatasetUploadRequestAutoSplitType0Ratios,
    )


T = TypeVar("T", bound="BeginDatasetUploadRequestAutoSplitType0")


@_attrs_define
class BeginDatasetUploadRequestAutoSplitType0:
    """Split by ratios when the package has no splits.json: each new task, in an order fixed by its id and the seed, goes
    to the split furthest below its share, within each value of the `stratify` fields of task.toml's [metadata]; a task
    of an earlier version stays where it was.

        Attributes:
            ratios (BeginDatasetUploadRequestAutoSplitType0Ratios): Two or more splits or a single train split. Ratios sum
                to 1.
            seed (int | Unset):  Default: 20261127.
            stratify (list[str] | Unset):
    """

    ratios: BeginDatasetUploadRequestAutoSplitType0Ratios
    seed: int | Unset = 20261127
    stratify: list[str] | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        ratios = self.ratios.to_dict()

        seed = self.seed

        stratify: list[str] | Unset = UNSET
        if not isinstance(self.stratify, Unset):
            stratify = self.stratify

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "ratios": ratios,
            }
        )
        if seed is not UNSET:
            field_dict["seed"] = seed
        if stratify is not UNSET:
            field_dict["stratify"] = stratify

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.begin_dataset_upload_request_auto_split_type_0_ratios import (
            BeginDatasetUploadRequestAutoSplitType0Ratios,
        )

        d = dict(src_dict)
        ratios = BeginDatasetUploadRequestAutoSplitType0Ratios.from_dict(
            d.pop("ratios")
        )

        seed = d.pop("seed", UNSET)

        stratify = cast(list[str], d.pop("stratify", UNSET))

        begin_dataset_upload_request_auto_split_type_0 = cls(
            ratios=ratios,
            seed=seed,
            stratify=stratify,
        )

        return begin_dataset_upload_request_auto_split_type_0

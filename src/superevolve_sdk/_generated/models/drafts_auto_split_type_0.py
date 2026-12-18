from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.drafts_auto_split_type_0_ratios import DraftsAutoSplitType0Ratios


T = TypeVar("T", bound="DraftsAutoSplitType0")


@_attrs_define
class DraftsAutoSplitType0:
    """The ratios new tasks are split by, as beginDatasetUpload takes them (seed and stratify filled in); null for the
    default split.

        Attributes:
            ratios (DraftsAutoSplitType0Ratios):
            seed (int):
            stratify (list[str]):
    """

    ratios: DraftsAutoSplitType0Ratios
    seed: int
    stratify: list[str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        ratios = self.ratios.to_dict()

        seed = self.seed

        stratify = self.stratify

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "ratios": ratios,
                "seed": seed,
                "stratify": stratify,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.drafts_auto_split_type_0_ratios import DraftsAutoSplitType0Ratios

        d = dict(src_dict)
        ratios = DraftsAutoSplitType0Ratios.from_dict(d.pop("ratios"))

        seed = d.pop("seed")

        stratify = cast(list[str], d.pop("stratify"))

        drafts_auto_split_type_0 = cls(
            ratios=ratios,
            seed=seed,
            stratify=stratify,
        )

        drafts_auto_split_type_0.additional_properties = d
        return drafts_auto_split_type_0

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

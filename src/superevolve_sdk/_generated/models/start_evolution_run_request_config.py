from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.start_evolution_run_request_config_method import (
    StartEvolutionRunRequestConfigMethod,
)
from ..types import UNSET, Unset

T = TypeVar("T", bound="StartEvolutionRunRequestConfig")


@_attrs_define
class StartEvolutionRunRequestConfig:
    """
    Attributes:
        model (str | Unset):
        method (StartEvolutionRunRequestConfigMethod | Unset):
    """

    model: str | Unset = UNSET
    method: StartEvolutionRunRequestConfigMethod | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        model = self.model

        method: str | Unset = UNSET
        if not isinstance(self.method, Unset):
            method = self.method.value

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if model is not UNSET:
            field_dict["model"] = model
        if method is not UNSET:
            field_dict["method"] = method

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        model = d.pop("model", UNSET)

        _method = d.pop("method", UNSET)
        method: StartEvolutionRunRequestConfigMethod | Unset
        if isinstance(_method, Unset):
            method = UNSET
        else:
            method = StartEvolutionRunRequestConfigMethod(_method)

        start_evolution_run_request_config = cls(
            model=model,
            method=method,
        )

        return start_evolution_run_request_config

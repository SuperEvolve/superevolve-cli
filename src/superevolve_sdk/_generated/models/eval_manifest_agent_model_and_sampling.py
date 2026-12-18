from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.eval_manifest_agent_model_and_sampling_kwargs import (
        EvalManifestAgentModelAndSamplingKwargs,
    )


T = TypeVar("T", bound="EvalManifestAgentModelAndSampling")


@_attrs_define
class EvalManifestAgentModelAndSampling:
    """
    Attributes:
        agent (str):
        provider (None | str):
        model (None | str):
        kwargs (EvalManifestAgentModelAndSamplingKwargs):
    """

    agent: str
    provider: None | str
    model: None | str
    kwargs: EvalManifestAgentModelAndSamplingKwargs
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        agent = self.agent

        provider: None | str
        provider = self.provider

        model: None | str
        model = self.model

        kwargs = self.kwargs.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "agent": agent,
                "provider": provider,
                "model": model,
                "kwargs": kwargs,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.eval_manifest_agent_model_and_sampling_kwargs import (
            EvalManifestAgentModelAndSamplingKwargs,
        )

        d = dict(src_dict)
        agent = d.pop("agent")

        def _parse_provider(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        provider = _parse_provider(d.pop("provider"))

        def _parse_model(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        model = _parse_model(d.pop("model"))

        kwargs = EvalManifestAgentModelAndSamplingKwargs.from_dict(d.pop("kwargs"))

        eval_manifest_agent_model_and_sampling = cls(
            agent=agent,
            provider=provider,
            model=model,
            kwargs=kwargs,
        )

        eval_manifest_agent_model_and_sampling.additional_properties = d
        return eval_manifest_agent_model_and_sampling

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

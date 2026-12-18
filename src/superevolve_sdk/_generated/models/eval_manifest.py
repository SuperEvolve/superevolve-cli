from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.eval_manifest_agent_model_and_sampling import (
        EvalManifestAgentModelAndSampling,
    )


T = TypeVar("T", bound="EvalManifest")


@_attrs_define
class EvalManifest:
    """What the run's result depends on, fixed when it starts and never changed. `split_digest` is the sha256 of the run's
    task ids, in order, joined by newlines. The judge model and metric digest identify optional grading inputs. Null
    `runtime_image_digest` and `harbor_version`: not recorded yet.

        Attributes:
            benchmark_version_digest (str):
            split_digest (str):
            grader_spec_digest (None):
            judge_model_snapshot (None | str):
            metric_script_sha256 (None | str):
            runtime (str):
            runtime_image_digest (None):
            harness_digest (None | str): The digest of the harness archive the run runs with; null without one.
            agent_model_and_sampling (EvalManifestAgentModelAndSampling):
            harbor_version (None):
    """

    benchmark_version_digest: str
    split_digest: str
    grader_spec_digest: None
    judge_model_snapshot: None | str
    metric_script_sha256: None | str
    runtime: str
    runtime_image_digest: None
    harness_digest: None | str
    agent_model_and_sampling: EvalManifestAgentModelAndSampling
    harbor_version: None
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        benchmark_version_digest = self.benchmark_version_digest

        split_digest = self.split_digest

        grader_spec_digest = self.grader_spec_digest

        judge_model_snapshot: None | str
        judge_model_snapshot = self.judge_model_snapshot

        metric_script_sha256: None | str
        metric_script_sha256 = self.metric_script_sha256

        runtime = self.runtime

        runtime_image_digest = self.runtime_image_digest

        harness_digest: None | str
        harness_digest = self.harness_digest

        agent_model_and_sampling = self.agent_model_and_sampling.to_dict()

        harbor_version = self.harbor_version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "benchmark_version_digest": benchmark_version_digest,
                "split_digest": split_digest,
                "grader_spec_digest": grader_spec_digest,
                "judge_model_snapshot": judge_model_snapshot,
                "metric_script_sha256": metric_script_sha256,
                "runtime": runtime,
                "runtime_image_digest": runtime_image_digest,
                "harness_digest": harness_digest,
                "agent_model_and_sampling": agent_model_and_sampling,
                "harbor_version": harbor_version,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.eval_manifest_agent_model_and_sampling import (
            EvalManifestAgentModelAndSampling,
        )

        d = dict(src_dict)
        benchmark_version_digest = d.pop("benchmark_version_digest")

        split_digest = d.pop("split_digest")

        grader_spec_digest = d.pop("grader_spec_digest")

        def _parse_judge_model_snapshot(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        judge_model_snapshot = _parse_judge_model_snapshot(
            d.pop("judge_model_snapshot")
        )

        def _parse_metric_script_sha256(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        metric_script_sha256 = _parse_metric_script_sha256(
            d.pop("metric_script_sha256")
        )

        runtime = d.pop("runtime")

        runtime_image_digest = d.pop("runtime_image_digest")

        def _parse_harness_digest(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        harness_digest = _parse_harness_digest(d.pop("harness_digest"))

        agent_model_and_sampling = EvalManifestAgentModelAndSampling.from_dict(
            d.pop("agent_model_and_sampling")
        )

        harbor_version = d.pop("harbor_version")

        eval_manifest = cls(
            benchmark_version_digest=benchmark_version_digest,
            split_digest=split_digest,
            grader_spec_digest=grader_spec_digest,
            judge_model_snapshot=judge_model_snapshot,
            metric_script_sha256=metric_script_sha256,
            runtime=runtime,
            runtime_image_digest=runtime_image_digest,
            harness_digest=harness_digest,
            agent_model_and_sampling=agent_model_and_sampling,
            harbor_version=harbor_version,
        )

        eval_manifest.additional_properties = d
        return eval_manifest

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

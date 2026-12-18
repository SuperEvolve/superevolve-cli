from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.benchmark_task_history_history_item_rewards_type_0 import (
        BenchmarkTaskHistoryHistoryItemRewardsType0,
    )
    from ..models.benchmark_task_history_history_item_usage_type_0 import (
        BenchmarkTaskHistoryHistoryItemUsageType0,
    )


T = TypeVar("T", bound="BenchmarkTaskHistoryHistoryItem")


@_attrs_define
class BenchmarkTaskHistoryHistoryItem:
    """
    Attributes:
        eval_run_id (str):
        evolve_run_id (None | str):
        agent (str):
        model (None | str):
        state (str):
        settled (bool):
        created_at (datetime.datetime):
        trial_id (None | str):
        trial_state (None | str):
        latest (bool | None):
        score (float | None):
        rewards (BenchmarkTaskHistoryHistoryItemRewardsType0 | None):
        error_type (None | str):
        usage (BenchmarkTaskHistoryHistoryItemUsageType0 | None):
    """

    eval_run_id: str
    evolve_run_id: None | str
    agent: str
    model: None | str
    state: str
    settled: bool
    created_at: datetime.datetime
    trial_id: None | str
    trial_state: None | str
    latest: bool | None
    score: float | None
    rewards: BenchmarkTaskHistoryHistoryItemRewardsType0 | None
    error_type: None | str
    usage: BenchmarkTaskHistoryHistoryItemUsageType0 | None
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.benchmark_task_history_history_item_rewards_type_0 import (
            BenchmarkTaskHistoryHistoryItemRewardsType0,
        )
        from ..models.benchmark_task_history_history_item_usage_type_0 import (
            BenchmarkTaskHistoryHistoryItemUsageType0,
        )

        eval_run_id = self.eval_run_id

        evolve_run_id: None | str
        evolve_run_id = self.evolve_run_id

        agent = self.agent

        model: None | str
        model = self.model

        state = self.state

        settled = self.settled

        created_at = self.created_at.isoformat()

        trial_id: None | str
        trial_id = self.trial_id

        trial_state: None | str
        trial_state = self.trial_state

        latest: bool | None
        latest = self.latest

        score: float | None
        score = self.score

        rewards: dict[str, Any] | None
        if isinstance(self.rewards, BenchmarkTaskHistoryHistoryItemRewardsType0):
            rewards = self.rewards.to_dict()
        else:
            rewards = self.rewards

        error_type: None | str
        error_type = self.error_type

        usage: dict[str, Any] | None
        if isinstance(self.usage, BenchmarkTaskHistoryHistoryItemUsageType0):
            usage = self.usage.to_dict()
        else:
            usage = self.usage

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "eval_run_id": eval_run_id,
                "evolve_run_id": evolve_run_id,
                "agent": agent,
                "model": model,
                "state": state,
                "settled": settled,
                "created_at": created_at,
                "trial_id": trial_id,
                "trial_state": trial_state,
                "latest": latest,
                "score": score,
                "rewards": rewards,
                "error_type": error_type,
                "usage": usage,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.benchmark_task_history_history_item_rewards_type_0 import (
            BenchmarkTaskHistoryHistoryItemRewardsType0,
        )
        from ..models.benchmark_task_history_history_item_usage_type_0 import (
            BenchmarkTaskHistoryHistoryItemUsageType0,
        )

        d = dict(src_dict)
        eval_run_id = d.pop("eval_run_id")

        def _parse_evolve_run_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        evolve_run_id = _parse_evolve_run_id(d.pop("evolve_run_id"))

        agent = d.pop("agent")

        def _parse_model(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        model = _parse_model(d.pop("model"))

        state = d.pop("state")

        settled = d.pop("settled")

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        def _parse_trial_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        trial_id = _parse_trial_id(d.pop("trial_id"))

        def _parse_trial_state(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        trial_state = _parse_trial_state(d.pop("trial_state"))

        def _parse_latest(data: object) -> bool | None:
            if data is None:
                return data
            return cast(bool | None, data)

        latest = _parse_latest(d.pop("latest"))

        def _parse_score(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        score = _parse_score(d.pop("score"))

        def _parse_rewards(
            data: object,
        ) -> BenchmarkTaskHistoryHistoryItemRewardsType0 | None:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                rewards_type_0 = BenchmarkTaskHistoryHistoryItemRewardsType0.from_dict(
                    data
                )

                return rewards_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(BenchmarkTaskHistoryHistoryItemRewardsType0 | None, data)

        rewards = _parse_rewards(d.pop("rewards"))

        def _parse_error_type(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        error_type = _parse_error_type(d.pop("error_type"))

        def _parse_usage(
            data: object,
        ) -> BenchmarkTaskHistoryHistoryItemUsageType0 | None:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                usage_type_0 = BenchmarkTaskHistoryHistoryItemUsageType0.from_dict(data)

                return usage_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(BenchmarkTaskHistoryHistoryItemUsageType0 | None, data)

        usage = _parse_usage(d.pop("usage"))

        benchmark_task_history_history_item = cls(
            eval_run_id=eval_run_id,
            evolve_run_id=evolve_run_id,
            agent=agent,
            model=model,
            state=state,
            settled=settled,
            created_at=created_at,
            trial_id=trial_id,
            trial_state=trial_state,
            latest=latest,
            score=score,
            rewards=rewards,
            error_type=error_type,
            usage=usage,
        )

        benchmark_task_history_history_item.additional_properties = d
        return benchmark_task_history_history_item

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

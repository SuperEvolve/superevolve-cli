from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.eval_trial_rewards_type_0 import EvalTrialRewardsType0
    from ..models.eval_trial_usage import EvalTrialUsage


T = TypeVar("T", bound="EvalTrial")


@_attrs_define
class EvalTrial:
    """
    Attributes:
        trial_id (str):
        task (str): The task id.
        trial (str): Harbor's name for this attempt.
        state (str):
        artifacts_readable (bool):
        rewards (EvalTrialRewardsType0 | None | Unset):
        error_type (None | str | Unset):
        usage (EvalTrialUsage | Unset):
        started_at (None | str | Unset):
        finished_at (None | str | Unset):
        has_valid_reward (bool | Unset): A finished attempt with an actual grade. Agent timeouts may be graded, driver
            and verifier failures never are. Raw rewards remain available for diagnosis.
        artifacts_state (str | Unset): File archival is independent of the trial grade and the run's settlement.
        artifacts_error (None | str | Unset): Missing artifacts or a storage failure, when reported.
    """

    trial_id: str
    task: str
    trial: str
    state: str
    artifacts_readable: bool
    rewards: EvalTrialRewardsType0 | None | Unset = UNSET
    error_type: None | str | Unset = UNSET
    usage: EvalTrialUsage | Unset = UNSET
    started_at: None | str | Unset = UNSET
    finished_at: None | str | Unset = UNSET
    has_valid_reward: bool | Unset = UNSET
    artifacts_state: str | Unset = UNSET
    artifacts_error: None | str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.eval_trial_rewards_type_0 import EvalTrialRewardsType0

        trial_id = self.trial_id

        task = self.task

        trial = self.trial

        state = self.state

        artifacts_readable = self.artifacts_readable

        rewards: dict[str, Any] | None | Unset
        if isinstance(self.rewards, Unset):
            rewards = UNSET
        elif isinstance(self.rewards, EvalTrialRewardsType0):
            rewards = self.rewards.to_dict()
        else:
            rewards = self.rewards

        error_type: None | str | Unset
        if isinstance(self.error_type, Unset):
            error_type = UNSET
        else:
            error_type = self.error_type

        usage: dict[str, Any] | Unset = UNSET
        if not isinstance(self.usage, Unset):
            usage = self.usage.to_dict()

        started_at: None | str | Unset
        if isinstance(self.started_at, Unset):
            started_at = UNSET
        else:
            started_at = self.started_at

        finished_at: None | str | Unset
        if isinstance(self.finished_at, Unset):
            finished_at = UNSET
        else:
            finished_at = self.finished_at

        has_valid_reward = self.has_valid_reward

        artifacts_state = self.artifacts_state

        artifacts_error: None | str | Unset
        if isinstance(self.artifacts_error, Unset):
            artifacts_error = UNSET
        else:
            artifacts_error = self.artifacts_error

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "trial_id": trial_id,
                "task": task,
                "trial": trial,
                "state": state,
                "artifacts_readable": artifacts_readable,
            }
        )
        if rewards is not UNSET:
            field_dict["rewards"] = rewards
        if error_type is not UNSET:
            field_dict["error_type"] = error_type
        if usage is not UNSET:
            field_dict["usage"] = usage
        if started_at is not UNSET:
            field_dict["started_at"] = started_at
        if finished_at is not UNSET:
            field_dict["finished_at"] = finished_at
        if has_valid_reward is not UNSET:
            field_dict["has_valid_reward"] = has_valid_reward
        if artifacts_state is not UNSET:
            field_dict["artifacts_state"] = artifacts_state
        if artifacts_error is not UNSET:
            field_dict["artifacts_error"] = artifacts_error

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.eval_trial_rewards_type_0 import EvalTrialRewardsType0
        from ..models.eval_trial_usage import EvalTrialUsage

        d = dict(src_dict)
        trial_id = d.pop("trial_id")

        task = d.pop("task")

        trial = d.pop("trial")

        state = d.pop("state")

        artifacts_readable = d.pop("artifacts_readable")

        def _parse_rewards(data: object) -> EvalTrialRewardsType0 | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                rewards_type_0 = EvalTrialRewardsType0.from_dict(data)

                return rewards_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(EvalTrialRewardsType0 | None | Unset, data)

        rewards = _parse_rewards(d.pop("rewards", UNSET))

        def _parse_error_type(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error_type = _parse_error_type(d.pop("error_type", UNSET))

        _usage = d.pop("usage", UNSET)
        usage: EvalTrialUsage | Unset
        if isinstance(_usage, Unset):
            usage = UNSET
        else:
            usage = EvalTrialUsage.from_dict(_usage)

        def _parse_started_at(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        started_at = _parse_started_at(d.pop("started_at", UNSET))

        def _parse_finished_at(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        finished_at = _parse_finished_at(d.pop("finished_at", UNSET))

        has_valid_reward = d.pop("has_valid_reward", UNSET)

        artifacts_state = d.pop("artifacts_state", UNSET)

        def _parse_artifacts_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        artifacts_error = _parse_artifacts_error(d.pop("artifacts_error", UNSET))

        eval_trial = cls(
            trial_id=trial_id,
            task=task,
            trial=trial,
            state=state,
            artifacts_readable=artifacts_readable,
            rewards=rewards,
            error_type=error_type,
            usage=usage,
            started_at=started_at,
            finished_at=finished_at,
            has_valid_reward=has_valid_reward,
            artifacts_state=artifacts_state,
            artifacts_error=artifacts_error,
        )

        eval_trial.additional_properties = d
        return eval_trial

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

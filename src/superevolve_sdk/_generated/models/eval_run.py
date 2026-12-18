from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.eval_manifest import EvalManifest
    from ..models.eval_run_environments_type_0 import EvalRunEnvironmentsType0
    from ..models.eval_run_metrics_type_0 import EvalRunMetricsType0
    from ..models.eval_run_rewards import EvalRunRewards
    from ..models.eval_run_trials import EvalRunTrials
    from ..models.eval_run_usage import EvalRunUsage
    from ..models.invalid_task import InvalidTask


T = TypeVar("T", bound="EvalRun")


@_attrs_define
class EvalRun:
    """
    Attributes:
        workspace_id (str):
        eval_run_id (str):
        type_ (str):
        state (str): Harbor's job states, and failed when Harbor never took the run. A run stays queued until the task
            images of its tasks are built (`environments`), and fails when one of them could not be built (`invalid_tasks`).
        trials (EvalRunTrials):
        metrics (EvalRunMetricsType0 | None): Dataset-level values returned by the frozen metric script when available.
        metric_script_sha256 (None | str):
        rewards (EvalRunRewards):
        benchmark (str):
        version (int):
        split (str):
        holdout (bool): The split is held out; trials answer scores only.
        agent (str):
        settled (bool): The run has ended for good, every trial's files are kept, every sandbox has ended and been
            charged, and every model call has been charged.
        manifest (EvalManifest): What the run's result depends on, fixed when it starts and never changed.
            `split_digest` is the sha256 of the run's task ids, in order, joined by newlines. The judge model and metric
            digest identify optional grading inputs. Null `runtime_image_digest` and `harbor_version`: not recorded yet.
        session_id (None | str): The hosted session it was started from (X-Session-Id); null when it was started from
            none
        name (str | Unset):
        source (str | Unset): Who initiated the run (`user`, `evolve`, `acceptance`, or `check` for basic and deep
            checks).
        evolve_run_id (None | str | Unset): Molt evolution run id when `source` is `evolve`; otherwise null.
        acceptance_id (None | str | Unset): Molt acceptance id when `source` is `acceptance`; otherwise null.
        created_at (datetime.datetime | Unset):
        finished_at (datetime.datetime | None | Unset):
        errors (int | Unset):
        retries (int | Unset):
        usage (EvalRunUsage | Unset):
        tasks (int | Unset):
        task_ids (list[str] | None | Unset): Only returned by getEvalRun. The exact ordered task IDs frozen at
            submission, including queued trials. Null for held-out splits, which can only be evaluated in full.
        attempts (int | Unset):
        concurrency (int | Unset):
        runtime (str | Unset):
        harness (None | str | Unset): The harness the run runs with, a candidate's id or NAME@vN.
        model_source (None | str | Unset):
        model (None | str | Unset):
        error (None | str | Unset):
        error_code (None | str | Unset): Set while the run cannot go on as it should, e.g. `gateway_unavailable` (the
            gateway does not answer) or `model_usage_missing` (a call logged as a success with no usage): its model calls
            cannot be read or priced yet, and it does not settle until they are; `env_builder_unavailable` or
            `env_builder_refused`: the service that builds task images does not answer or refuses, and the run stays queued
            until it does. A run that failed because a task image could not be built has the build's code:
            `env_build_failed` (a step of the task's own build failed), `env_base_unavailable` (its FROM could not be
            pulled), `env_base_unsupported` (the base lacks what a trial needs: bash, a glibc that runs dsh, git, tmux, curl
            or ps; the message names what), `env_overlay_unavailable`, `env_build_timeout` or `env_push_failed`.
        invalid_tasks (list[InvalidTask] | Unset): The tasks of a run that failed because their task images could not be
            built, each with the build's code and message (the end of its log among it), at most 50. A later run asks for
            those images again.
        environments (EvalRunEnvironmentsType0 | None | Unset): The task images the run's tasks start from (one per
            distinct build part of their Dockerfiles; a task without a Dockerfile needs none), and how many are ready or
            being built as the service last saw them. Null until the service has looked at them.
        idempotent_replay (bool | Unset):
    """

    workspace_id: str
    eval_run_id: str
    type_: str
    state: str
    trials: EvalRunTrials
    metrics: EvalRunMetricsType0 | None
    metric_script_sha256: None | str
    rewards: EvalRunRewards
    benchmark: str
    version: int
    split: str
    holdout: bool
    agent: str
    settled: bool
    manifest: EvalManifest
    session_id: None | str
    name: str | Unset = UNSET
    source: str | Unset = UNSET
    evolve_run_id: None | str | Unset = UNSET
    acceptance_id: None | str | Unset = UNSET
    created_at: datetime.datetime | Unset = UNSET
    finished_at: datetime.datetime | None | Unset = UNSET
    errors: int | Unset = UNSET
    retries: int | Unset = UNSET
    usage: EvalRunUsage | Unset = UNSET
    tasks: int | Unset = UNSET
    task_ids: list[str] | None | Unset = UNSET
    attempts: int | Unset = UNSET
    concurrency: int | Unset = UNSET
    runtime: str | Unset = UNSET
    harness: None | str | Unset = UNSET
    model_source: None | str | Unset = UNSET
    model: None | str | Unset = UNSET
    error: None | str | Unset = UNSET
    error_code: None | str | Unset = UNSET
    invalid_tasks: list[InvalidTask] | Unset = UNSET
    environments: EvalRunEnvironmentsType0 | None | Unset = UNSET
    idempotent_replay: bool | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.eval_run_environments_type_0 import EvalRunEnvironmentsType0
        from ..models.eval_run_metrics_type_0 import EvalRunMetricsType0

        workspace_id = self.workspace_id

        eval_run_id = self.eval_run_id

        type_ = self.type_

        state = self.state

        trials = self.trials.to_dict()

        metrics: dict[str, Any] | None
        if isinstance(self.metrics, EvalRunMetricsType0):
            metrics = self.metrics.to_dict()
        else:
            metrics = self.metrics

        metric_script_sha256: None | str
        metric_script_sha256 = self.metric_script_sha256

        rewards = self.rewards.to_dict()

        benchmark = self.benchmark

        version = self.version

        split = self.split

        holdout = self.holdout

        agent = self.agent

        settled = self.settled

        manifest = self.manifest.to_dict()

        session_id: None | str
        session_id = self.session_id

        name = self.name

        source = self.source

        evolve_run_id: None | str | Unset
        if isinstance(self.evolve_run_id, Unset):
            evolve_run_id = UNSET
        else:
            evolve_run_id = self.evolve_run_id

        acceptance_id: None | str | Unset
        if isinstance(self.acceptance_id, Unset):
            acceptance_id = UNSET
        else:
            acceptance_id = self.acceptance_id

        created_at: str | Unset = UNSET
        if not isinstance(self.created_at, Unset):
            created_at = self.created_at.isoformat()

        finished_at: None | str | Unset
        if isinstance(self.finished_at, Unset):
            finished_at = UNSET
        elif isinstance(self.finished_at, datetime.datetime):
            finished_at = self.finished_at.isoformat()
        else:
            finished_at = self.finished_at

        errors = self.errors

        retries = self.retries

        usage: dict[str, Any] | Unset = UNSET
        if not isinstance(self.usage, Unset):
            usage = self.usage.to_dict()

        tasks = self.tasks

        task_ids: list[str] | None | Unset
        if isinstance(self.task_ids, Unset):
            task_ids = UNSET
        elif isinstance(self.task_ids, list):
            task_ids = self.task_ids

        else:
            task_ids = self.task_ids

        attempts = self.attempts

        concurrency = self.concurrency

        runtime = self.runtime

        harness: None | str | Unset
        if isinstance(self.harness, Unset):
            harness = UNSET
        else:
            harness = self.harness

        model_source: None | str | Unset
        if isinstance(self.model_source, Unset):
            model_source = UNSET
        else:
            model_source = self.model_source

        model: None | str | Unset
        if isinstance(self.model, Unset):
            model = UNSET
        else:
            model = self.model

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        error_code: None | str | Unset
        if isinstance(self.error_code, Unset):
            error_code = UNSET
        else:
            error_code = self.error_code

        invalid_tasks: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.invalid_tasks, Unset):
            invalid_tasks = []
            for invalid_tasks_item_data in self.invalid_tasks:
                invalid_tasks_item = invalid_tasks_item_data.to_dict()
                invalid_tasks.append(invalid_tasks_item)

        environments: dict[str, Any] | None | Unset
        if isinstance(self.environments, Unset):
            environments = UNSET
        elif isinstance(self.environments, EvalRunEnvironmentsType0):
            environments = self.environments.to_dict()
        else:
            environments = self.environments

        idempotent_replay = self.idempotent_replay

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "workspace_id": workspace_id,
                "eval_run_id": eval_run_id,
                "type": type_,
                "state": state,
                "trials": trials,
                "metrics": metrics,
                "metric_script_sha256": metric_script_sha256,
                "rewards": rewards,
                "benchmark": benchmark,
                "version": version,
                "split": split,
                "holdout": holdout,
                "agent": agent,
                "settled": settled,
                "manifest": manifest,
                "session_id": session_id,
            }
        )
        if name is not UNSET:
            field_dict["name"] = name
        if source is not UNSET:
            field_dict["source"] = source
        if evolve_run_id is not UNSET:
            field_dict["evolve_run_id"] = evolve_run_id
        if acceptance_id is not UNSET:
            field_dict["acceptance_id"] = acceptance_id
        if created_at is not UNSET:
            field_dict["created_at"] = created_at
        if finished_at is not UNSET:
            field_dict["finished_at"] = finished_at
        if errors is not UNSET:
            field_dict["errors"] = errors
        if retries is not UNSET:
            field_dict["retries"] = retries
        if usage is not UNSET:
            field_dict["usage"] = usage
        if tasks is not UNSET:
            field_dict["tasks"] = tasks
        if task_ids is not UNSET:
            field_dict["task_ids"] = task_ids
        if attempts is not UNSET:
            field_dict["attempts"] = attempts
        if concurrency is not UNSET:
            field_dict["concurrency"] = concurrency
        if runtime is not UNSET:
            field_dict["runtime"] = runtime
        if harness is not UNSET:
            field_dict["harness"] = harness
        if model_source is not UNSET:
            field_dict["model_source"] = model_source
        if model is not UNSET:
            field_dict["model"] = model
        if error is not UNSET:
            field_dict["error"] = error
        if error_code is not UNSET:
            field_dict["error_code"] = error_code
        if invalid_tasks is not UNSET:
            field_dict["invalid_tasks"] = invalid_tasks
        if environments is not UNSET:
            field_dict["environments"] = environments
        if idempotent_replay is not UNSET:
            field_dict["idempotent_replay"] = idempotent_replay

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.eval_manifest import EvalManifest
        from ..models.eval_run_environments_type_0 import EvalRunEnvironmentsType0
        from ..models.eval_run_metrics_type_0 import EvalRunMetricsType0
        from ..models.eval_run_rewards import EvalRunRewards
        from ..models.eval_run_trials import EvalRunTrials
        from ..models.eval_run_usage import EvalRunUsage
        from ..models.invalid_task import InvalidTask

        d = dict(src_dict)
        workspace_id = d.pop("workspace_id")

        eval_run_id = d.pop("eval_run_id")

        type_ = d.pop("type")

        state = d.pop("state")

        trials = EvalRunTrials.from_dict(d.pop("trials"))

        def _parse_metrics(data: object) -> EvalRunMetricsType0 | None:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                metrics_type_0 = EvalRunMetricsType0.from_dict(data)

                return metrics_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(EvalRunMetricsType0 | None, data)

        metrics = _parse_metrics(d.pop("metrics"))

        def _parse_metric_script_sha256(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        metric_script_sha256 = _parse_metric_script_sha256(
            d.pop("metric_script_sha256")
        )

        rewards = EvalRunRewards.from_dict(d.pop("rewards"))

        benchmark = d.pop("benchmark")

        version = d.pop("version")

        split = d.pop("split")

        holdout = d.pop("holdout")

        agent = d.pop("agent")

        settled = d.pop("settled")

        manifest = EvalManifest.from_dict(d.pop("manifest"))

        def _parse_session_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        session_id = _parse_session_id(d.pop("session_id"))

        name = d.pop("name", UNSET)

        source = d.pop("source", UNSET)

        def _parse_evolve_run_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        evolve_run_id = _parse_evolve_run_id(d.pop("evolve_run_id", UNSET))

        def _parse_acceptance_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        acceptance_id = _parse_acceptance_id(d.pop("acceptance_id", UNSET))

        _created_at = d.pop("created_at", UNSET)
        created_at: datetime.datetime | Unset
        if isinstance(_created_at, Unset):
            created_at = UNSET
        else:
            created_at = datetime.datetime.fromisoformat(_created_at)

        def _parse_finished_at(data: object) -> datetime.datetime | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                finished_at_type_0 = datetime.datetime.fromisoformat(data)

                return finished_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None | Unset, data)

        finished_at = _parse_finished_at(d.pop("finished_at", UNSET))

        errors = d.pop("errors", UNSET)

        retries = d.pop("retries", UNSET)

        _usage = d.pop("usage", UNSET)
        usage: EvalRunUsage | Unset
        if isinstance(_usage, Unset):
            usage = UNSET
        else:
            usage = EvalRunUsage.from_dict(_usage)

        tasks = d.pop("tasks", UNSET)

        def _parse_task_ids(data: object) -> list[str] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                task_ids_type_0 = cast(list[str], data)

                return task_ids_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[str] | None | Unset, data)

        task_ids = _parse_task_ids(d.pop("task_ids", UNSET))

        attempts = d.pop("attempts", UNSET)

        concurrency = d.pop("concurrency", UNSET)

        runtime = d.pop("runtime", UNSET)

        def _parse_harness(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        harness = _parse_harness(d.pop("harness", UNSET))

        def _parse_model_source(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        model_source = _parse_model_source(d.pop("model_source", UNSET))

        def _parse_model(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        model = _parse_model(d.pop("model", UNSET))

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_error_code(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error_code = _parse_error_code(d.pop("error_code", UNSET))

        _invalid_tasks = d.pop("invalid_tasks", UNSET)
        invalid_tasks: list[InvalidTask] | Unset = UNSET
        if _invalid_tasks is not UNSET:
            invalid_tasks = []
            for invalid_tasks_item_data in _invalid_tasks:
                invalid_tasks_item = InvalidTask.from_dict(invalid_tasks_item_data)

                invalid_tasks.append(invalid_tasks_item)

        def _parse_environments(
            data: object,
        ) -> EvalRunEnvironmentsType0 | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                environments_type_0 = EvalRunEnvironmentsType0.from_dict(data)

                return environments_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(EvalRunEnvironmentsType0 | None | Unset, data)

        environments = _parse_environments(d.pop("environments", UNSET))

        idempotent_replay = d.pop("idempotent_replay", UNSET)

        eval_run = cls(
            workspace_id=workspace_id,
            eval_run_id=eval_run_id,
            type_=type_,
            state=state,
            trials=trials,
            metrics=metrics,
            metric_script_sha256=metric_script_sha256,
            rewards=rewards,
            benchmark=benchmark,
            version=version,
            split=split,
            holdout=holdout,
            agent=agent,
            settled=settled,
            manifest=manifest,
            session_id=session_id,
            name=name,
            source=source,
            evolve_run_id=evolve_run_id,
            acceptance_id=acceptance_id,
            created_at=created_at,
            finished_at=finished_at,
            errors=errors,
            retries=retries,
            usage=usage,
            tasks=tasks,
            task_ids=task_ids,
            attempts=attempts,
            concurrency=concurrency,
            runtime=runtime,
            harness=harness,
            model_source=model_source,
            model=model,
            error=error,
            error_code=error_code,
            invalid_tasks=invalid_tasks,
            environments=environments,
            idempotent_replay=idempotent_replay,
        )

        eval_run.additional_properties = d
        return eval_run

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

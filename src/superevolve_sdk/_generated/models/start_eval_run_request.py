from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define

from ..models.start_eval_run_request_type import StartEvalRunRequestType
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.start_eval_run_request_agent import StartEvalRunRequestAgent
    from ..models.start_eval_run_request_benchmark import StartEvalRunRequestBenchmark
    from ..models.start_eval_run_request_sandbox import StartEvalRunRequestSandbox
    from ..models.start_eval_run_request_verifier_env import (
        StartEvalRunRequestVerifierEnv,
    )


T = TypeVar("T", bound="StartEvalRunRequest")


@_attrs_define
class StartEvalRunRequest:
    """
    Attributes:
        type_ (StartEvalRunRequestType): `nop` does nothing, `oracle` runs each task's solution, and `agent` runs the
            selected ACP driver.
        benchmark (StartEvalRunRequestBenchmark):
        tasks (list[str] | None | Unset): Task ids or globs in a non-held-out split. Omit tasks and limit for a held-out
            split.
        limit (int | None | Unset):
        concurrency (int | Unset):  Default: 1.
        attempts (int | Unset):  Default: 1.
        agent (StartEvalRunRequestAgent | Unset): Required when `type` is `agent`, unless `harness` names a version,
            whose agent it then runs.
        harness (None | str | Unset): A candidate's id, NAME (its latest version) or NAME@vN, resolved when the run is
            admitted; the run records the candidate's id or NAME@vN (`invalid_harness_ref` when malformed).
        sandbox (StartEvalRunRequestSandbox | Unset):
        verifier_env (StartEvalRunRequestVerifierEnv | Unset):
    """

    type_: StartEvalRunRequestType
    benchmark: StartEvalRunRequestBenchmark
    tasks: list[str] | None | Unset = UNSET
    limit: int | None | Unset = UNSET
    concurrency: int | Unset = 1
    attempts: int | Unset = 1
    agent: StartEvalRunRequestAgent | Unset = UNSET
    harness: None | str | Unset = UNSET
    sandbox: StartEvalRunRequestSandbox | Unset = UNSET
    verifier_env: StartEvalRunRequestVerifierEnv | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        type_ = self.type_.value

        benchmark = self.benchmark.to_dict()

        tasks: list[str] | None | Unset
        if isinstance(self.tasks, Unset):
            tasks = UNSET
        elif isinstance(self.tasks, list):
            tasks = self.tasks

        else:
            tasks = self.tasks

        limit: int | None | Unset
        if isinstance(self.limit, Unset):
            limit = UNSET
        else:
            limit = self.limit

        concurrency = self.concurrency

        attempts = self.attempts

        agent: dict[str, Any] | Unset = UNSET
        if not isinstance(self.agent, Unset):
            agent = self.agent.to_dict()

        harness: None | str | Unset
        if isinstance(self.harness, Unset):
            harness = UNSET
        else:
            harness = self.harness

        sandbox: dict[str, Any] | Unset = UNSET
        if not isinstance(self.sandbox, Unset):
            sandbox = self.sandbox.to_dict()

        verifier_env: dict[str, Any] | Unset = UNSET
        if not isinstance(self.verifier_env, Unset):
            verifier_env = self.verifier_env.to_dict()

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "type": type_,
                "benchmark": benchmark,
            }
        )
        if tasks is not UNSET:
            field_dict["tasks"] = tasks
        if limit is not UNSET:
            field_dict["limit"] = limit
        if concurrency is not UNSET:
            field_dict["concurrency"] = concurrency
        if attempts is not UNSET:
            field_dict["attempts"] = attempts
        if agent is not UNSET:
            field_dict["agent"] = agent
        if harness is not UNSET:
            field_dict["harness"] = harness
        if sandbox is not UNSET:
            field_dict["sandbox"] = sandbox
        if verifier_env is not UNSET:
            field_dict["verifier_env"] = verifier_env

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.start_eval_run_request_agent import StartEvalRunRequestAgent
        from ..models.start_eval_run_request_benchmark import (
            StartEvalRunRequestBenchmark,
        )
        from ..models.start_eval_run_request_sandbox import StartEvalRunRequestSandbox
        from ..models.start_eval_run_request_verifier_env import (
            StartEvalRunRequestVerifierEnv,
        )

        d = dict(src_dict)
        type_ = StartEvalRunRequestType(d.pop("type"))

        benchmark = StartEvalRunRequestBenchmark.from_dict(d.pop("benchmark"))

        def _parse_tasks(data: object) -> list[str] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                tasks_type_0 = cast(list[str], data)

                return tasks_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[str] | None | Unset, data)

        tasks = _parse_tasks(d.pop("tasks", UNSET))

        def _parse_limit(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        limit = _parse_limit(d.pop("limit", UNSET))

        concurrency = d.pop("concurrency", UNSET)

        attempts = d.pop("attempts", UNSET)

        _agent = d.pop("agent", UNSET)
        agent: StartEvalRunRequestAgent | Unset
        if isinstance(_agent, Unset):
            agent = UNSET
        else:
            agent = StartEvalRunRequestAgent.from_dict(_agent)

        def _parse_harness(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        harness = _parse_harness(d.pop("harness", UNSET))

        _sandbox = d.pop("sandbox", UNSET)
        sandbox: StartEvalRunRequestSandbox | Unset
        if isinstance(_sandbox, Unset):
            sandbox = UNSET
        else:
            sandbox = StartEvalRunRequestSandbox.from_dict(_sandbox)

        _verifier_env = d.pop("verifier_env", UNSET)
        verifier_env: StartEvalRunRequestVerifierEnv | Unset
        if isinstance(_verifier_env, Unset):
            verifier_env = UNSET
        else:
            verifier_env = StartEvalRunRequestVerifierEnv.from_dict(_verifier_env)

        start_eval_run_request = cls(
            type_=type_,
            benchmark=benchmark,
            tasks=tasks,
            limit=limit,
            concurrency=concurrency,
            attempts=attempts,
            agent=agent,
            harness=harness,
            sandbox=sandbox,
            verifier_env=verifier_env,
        )

        return start_eval_run_request

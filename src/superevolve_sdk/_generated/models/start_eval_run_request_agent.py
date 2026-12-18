from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define

from ..models.start_eval_run_request_agent_name import StartEvalRunRequestAgentName
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.start_eval_run_request_agent_env import StartEvalRunRequestAgentEnv
    from ..models.start_eval_run_request_agent_kwargs import (
        StartEvalRunRequestAgentKwargs,
    )


T = TypeVar("T", bound="StartEvalRunRequestAgent")


@_attrs_define
class StartEvalRunRequestAgent:
    """Required when `type` is `agent`, unless `harness` names a version, whose agent it then runs.

    Attributes:
        name (StartEvalRunRequestAgentName | Unset): An installed ACP driver. With a named harness version, its agent
            (`invalid_run` for another). A custom agent requires a harness with its entry point.
        model (None | str | Unset): A priced gateway model, or `bridge/model` for the caller's own OpenCode inference on
            non-held-out tasks. An omitted model uses the platform default.
        base_url (None | str | Unset): Refused when set (`agent_unavailable`). Configure user model addresses and
            credentials on the local bridge only.
        api_key_name (None | str | Unset): Refused when set (`agent_unavailable`).
        api_format (None | str | Unset): Refused when set (`agent_unavailable`).
        env (StartEvalRunRequestAgentEnv | Unset): Refused when not empty (`agent_unavailable`).
        kwargs (StartEvalRunRequestAgentKwargs | Unset):
    """

    name: StartEvalRunRequestAgentName | Unset = UNSET
    model: None | str | Unset = UNSET
    base_url: None | str | Unset = UNSET
    api_key_name: None | str | Unset = UNSET
    api_format: None | str | Unset = UNSET
    env: StartEvalRunRequestAgentEnv | Unset = UNSET
    kwargs: StartEvalRunRequestAgentKwargs | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        name: str | Unset = UNSET
        if not isinstance(self.name, Unset):
            name = self.name.value

        model: None | str | Unset
        if isinstance(self.model, Unset):
            model = UNSET
        else:
            model = self.model

        base_url: None | str | Unset
        if isinstance(self.base_url, Unset):
            base_url = UNSET
        else:
            base_url = self.base_url

        api_key_name: None | str | Unset
        if isinstance(self.api_key_name, Unset):
            api_key_name = UNSET
        else:
            api_key_name = self.api_key_name

        api_format: None | str | Unset
        if isinstance(self.api_format, Unset):
            api_format = UNSET
        else:
            api_format = self.api_format

        env: dict[str, Any] | Unset = UNSET
        if not isinstance(self.env, Unset):
            env = self.env.to_dict()

        kwargs: dict[str, Any] | Unset = UNSET
        if not isinstance(self.kwargs, Unset):
            kwargs = self.kwargs.to_dict()

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if name is not UNSET:
            field_dict["name"] = name
        if model is not UNSET:
            field_dict["model"] = model
        if base_url is not UNSET:
            field_dict["base_url"] = base_url
        if api_key_name is not UNSET:
            field_dict["api_key_name"] = api_key_name
        if api_format is not UNSET:
            field_dict["api_format"] = api_format
        if env is not UNSET:
            field_dict["env"] = env
        if kwargs is not UNSET:
            field_dict["kwargs"] = kwargs

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.start_eval_run_request_agent_env import (
            StartEvalRunRequestAgentEnv,
        )
        from ..models.start_eval_run_request_agent_kwargs import (
            StartEvalRunRequestAgentKwargs,
        )

        d = dict(src_dict)
        _name = d.pop("name", UNSET)
        name: StartEvalRunRequestAgentName | Unset
        if isinstance(_name, Unset):
            name = UNSET
        else:
            name = StartEvalRunRequestAgentName(_name)

        def _parse_model(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        model = _parse_model(d.pop("model", UNSET))

        def _parse_base_url(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        base_url = _parse_base_url(d.pop("base_url", UNSET))

        def _parse_api_key_name(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        api_key_name = _parse_api_key_name(d.pop("api_key_name", UNSET))

        def _parse_api_format(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        api_format = _parse_api_format(d.pop("api_format", UNSET))

        _env = d.pop("env", UNSET)
        env: StartEvalRunRequestAgentEnv | Unset
        if isinstance(_env, Unset):
            env = UNSET
        else:
            env = StartEvalRunRequestAgentEnv.from_dict(_env)

        _kwargs = d.pop("kwargs", UNSET)
        kwargs: StartEvalRunRequestAgentKwargs | Unset
        if isinstance(_kwargs, Unset):
            kwargs = UNSET
        else:
            kwargs = StartEvalRunRequestAgentKwargs.from_dict(_kwargs)

        start_eval_run_request_agent = cls(
            name=name,
            model=model,
            base_url=base_url,
            api_key_name=api_key_name,
            api_format=api_format,
            env=env,
            kwargs=kwargs,
        )

        return start_eval_run_request_agent

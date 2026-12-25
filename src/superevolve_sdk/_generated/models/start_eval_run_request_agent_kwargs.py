from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.adapter_spec import AdapterSpec


T = TypeVar("T", bound="StartEvalRunRequestAgentKwargs")


@_attrs_define
class StartEvalRunRequestAgentKwargs:
    """
    Attributes:
        adapter_spec (AdapterSpec | Unset):
        tools (bool | Unset): Whether the agent can find and call the workspace's tools while it works, as whoever
            starts the run has them, on any split. Each successful call costs its price. Without it the agent has none.
        deadline_sec (int | Unset): Seconds the driver may run on a task before it is stopped (1500 when absent).
    """

    adapter_spec: AdapterSpec | Unset = UNSET
    tools: bool | Unset = UNSET
    deadline_sec: int | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        adapter_spec: dict[str, Any] | Unset = UNSET
        if not isinstance(self.adapter_spec, Unset):
            adapter_spec = self.adapter_spec.to_dict()

        tools = self.tools

        deadline_sec = self.deadline_sec

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if adapter_spec is not UNSET:
            field_dict["adapter_spec"] = adapter_spec
        if tools is not UNSET:
            field_dict["tools"] = tools
        if deadline_sec is not UNSET:
            field_dict["deadline_sec"] = deadline_sec

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.adapter_spec import AdapterSpec

        d = dict(src_dict)
        _adapter_spec = d.pop("adapter_spec", UNSET)
        adapter_spec: AdapterSpec | Unset
        if isinstance(_adapter_spec, Unset):
            adapter_spec = UNSET
        else:
            adapter_spec = AdapterSpec.from_dict(_adapter_spec)

        tools = d.pop("tools", UNSET)

        deadline_sec = d.pop("deadline_sec", UNSET)

        start_eval_run_request_agent_kwargs = cls(
            adapter_spec=adapter_spec,
            tools=tools,
            deadline_sec=deadline_sec,
        )

        return start_eval_run_request_agent_kwargs

from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.session_turn_usage_type_0 import SessionTurnUsageType0
    from ..models.turn_problem import TurnProblem


T = TypeVar("T", bound="SessionTurn")


@_attrs_define
class SessionTurn:
    """
    Attributes:
        turn (int):
        driver (str):
        model (str):
        started_at (datetime.datetime):
        ended_at (datetime.datetime | None): Null while it runs.
        stop_reason (None | str): The agent's own end of the prompt (ACP's stopReason); null while it runs or when it
            ended with a problem.
        problem (None | TurnProblem):
        usage (None | SessionTurnUsageType0): The tokens the driver reported the prompt used (ACP's Usage), when it
            reported any.
        replaced (bool): Whether the member went back to an earlier turn, leaving this one out of the conversation.
        replaced_at (datetime.datetime | None): When the member went back before it; the turns one going back replaced
            share it. Null for a turn of the conversation.
    """

    turn: int
    driver: str
    model: str
    started_at: datetime.datetime
    ended_at: datetime.datetime | None
    stop_reason: None | str
    problem: None | TurnProblem
    usage: None | SessionTurnUsageType0
    replaced: bool
    replaced_at: datetime.datetime | None
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.session_turn_usage_type_0 import SessionTurnUsageType0
        from ..models.turn_problem import TurnProblem

        turn = self.turn

        driver = self.driver

        model = self.model

        started_at = self.started_at.isoformat()

        ended_at: None | str
        if isinstance(self.ended_at, datetime.datetime):
            ended_at = self.ended_at.isoformat()
        else:
            ended_at = self.ended_at

        stop_reason: None | str
        stop_reason = self.stop_reason

        problem: dict[str, Any] | None
        if isinstance(self.problem, TurnProblem):
            problem = self.problem.to_dict()
        else:
            problem = self.problem

        usage: dict[str, Any] | None
        if isinstance(self.usage, SessionTurnUsageType0):
            usage = self.usage.to_dict()
        else:
            usage = self.usage

        replaced = self.replaced

        replaced_at: None | str
        if isinstance(self.replaced_at, datetime.datetime):
            replaced_at = self.replaced_at.isoformat()
        else:
            replaced_at = self.replaced_at

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "turn": turn,
                "driver": driver,
                "model": model,
                "started_at": started_at,
                "ended_at": ended_at,
                "stop_reason": stop_reason,
                "problem": problem,
                "usage": usage,
                "replaced": replaced,
                "replaced_at": replaced_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.session_turn_usage_type_0 import SessionTurnUsageType0
        from ..models.turn_problem import TurnProblem

        d = dict(src_dict)
        turn = d.pop("turn")

        driver = d.pop("driver")

        model = d.pop("model")

        started_at = datetime.datetime.fromisoformat(d.pop("started_at"))

        def _parse_ended_at(data: object) -> datetime.datetime | None:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                ended_at_type_0 = datetime.datetime.fromisoformat(data)

                return ended_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None, data)

        ended_at = _parse_ended_at(d.pop("ended_at"))

        def _parse_stop_reason(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        stop_reason = _parse_stop_reason(d.pop("stop_reason"))

        def _parse_problem(data: object) -> None | TurnProblem:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                problem_type_0 = TurnProblem.from_dict(data)

                return problem_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | TurnProblem, data)

        problem = _parse_problem(d.pop("problem"))

        def _parse_usage(data: object) -> None | SessionTurnUsageType0:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                usage_type_0 = SessionTurnUsageType0.from_dict(data)

                return usage_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | SessionTurnUsageType0, data)

        usage = _parse_usage(d.pop("usage"))

        replaced = d.pop("replaced")

        def _parse_replaced_at(data: object) -> datetime.datetime | None:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                replaced_at_type_0 = datetime.datetime.fromisoformat(data)

                return replaced_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None, data)

        replaced_at = _parse_replaced_at(d.pop("replaced_at"))

        session_turn = cls(
            turn=turn,
            driver=driver,
            model=model,
            started_at=started_at,
            ended_at=ended_at,
            stop_reason=stop_reason,
            problem=problem,
            usage=usage,
            replaced=replaced,
            replaced_at=replaced_at,
        )

        session_turn.additional_properties = d
        return session_turn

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

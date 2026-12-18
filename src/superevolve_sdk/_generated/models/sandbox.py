from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="Sandbox")


@_attrs_define
class Sandbox:
    """
    Attributes:
        sandbox_id (str):
        sandbox_class (str): What it is for: a member's own (member), of which a member has at most one in an account
            that is creating, running or paused; or the sandbox SuperEvolve's service runs one job in and ends with it, a
            benchmark-building job or an evolution run's meta-agents (job, listed to an account owner only)
        user_id (None | str): The member whose sandbox it is; null on a job sandbox, and on one an account API key
            started before 2026-12-03, which has ended
        runtime (str):
        idle_seconds (int): How long it waits for a keepalive before it pauses itself; the deployment's when it was
            started
        storage (str): Where it keeps its files, fixed when it was started: `efs`, the member's own Filespace on the
            cloud's file storage, mounted at `/mnt/efs/`, which outlives the sandbox (the next one mounts it again); or
            `instance_disk`, its own disk, which a pause keeps and a delete loses (every job sandbox, and every sandbox
            where the deployment has no file storage)
        state (str): As last known: what a route did, or what the charging pass (every few minutes) found. `ended` and
            `failed` are final; a sandbox that paused itself shows `paused` once a pass has seen it.
        state_reason (None | str): Why it is paused (`requested`, `insufficient_credits`, `idle`: nobody kept it alive),
            ended (`deleted`, `gone`: the cloud's sandbox was found gone, `paused_expired`: a member's sandbox deleted after
            3 days paused) or failed (the stable code of what refused it, or `create_unanswered`)
        active_seconds (int): The seconds of it charged so far (paused time excluded): priced by the second and deducted
            by the hour, so while it runs this grows by each full hour, and once it pauses or ends the charging pass adds
            the rest
        created_at (datetime.datetime):
        ended_at (datetime.datetime | None):
    """

    sandbox_id: str
    sandbox_class: str
    user_id: None | str
    runtime: str
    idle_seconds: int
    storage: str
    state: str
    state_reason: None | str
    active_seconds: int
    created_at: datetime.datetime
    ended_at: datetime.datetime | None
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        sandbox_id = self.sandbox_id

        sandbox_class = self.sandbox_class

        user_id: None | str
        user_id = self.user_id

        runtime = self.runtime

        idle_seconds = self.idle_seconds

        storage = self.storage

        state = self.state

        state_reason: None | str
        state_reason = self.state_reason

        active_seconds = self.active_seconds

        created_at = self.created_at.isoformat()

        ended_at: None | str
        if isinstance(self.ended_at, datetime.datetime):
            ended_at = self.ended_at.isoformat()
        else:
            ended_at = self.ended_at

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "sandbox_id": sandbox_id,
                "sandbox_class": sandbox_class,
                "user_id": user_id,
                "runtime": runtime,
                "idle_seconds": idle_seconds,
                "storage": storage,
                "state": state,
                "state_reason": state_reason,
                "active_seconds": active_seconds,
                "created_at": created_at,
                "ended_at": ended_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        sandbox_id = d.pop("sandbox_id")

        sandbox_class = d.pop("sandbox_class")

        def _parse_user_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        user_id = _parse_user_id(d.pop("user_id"))

        runtime = d.pop("runtime")

        idle_seconds = d.pop("idle_seconds")

        storage = d.pop("storage")

        state = d.pop("state")

        def _parse_state_reason(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        state_reason = _parse_state_reason(d.pop("state_reason"))

        active_seconds = d.pop("active_seconds")

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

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

        sandbox = cls(
            sandbox_id=sandbox_id,
            sandbox_class=sandbox_class,
            user_id=user_id,
            runtime=runtime,
            idle_seconds=idle_seconds,
            storage=storage,
            state=state,
            state_reason=state_reason,
            active_seconds=active_seconds,
            created_at=created_at,
            ended_at=ended_at,
        )

        sandbox.additional_properties = d
        return sandbox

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

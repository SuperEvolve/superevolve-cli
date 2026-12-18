from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.hosted_session_models import HostedSessionModels


T = TypeVar("T", bound="HostedSession")


@_attrs_define
class HostedSession:
    """
    Attributes:
        workspace_id (str):
        session_id (str):
        driver (str): The driver the session's next turn runs on (Claude Code `claude`, Codex `codex`, DeepSeek Harness
            `dsh`).
        model (str): The model the session's next turn runs on, as the model gateway names it.
        models (HostedSessionModels): The model last chosen on each driver the session ran or was set to, by the
            driver's name; switching back to a driver runs it on that model again.
        status (str):
        created_at (datetime.datetime):
        running_turn (int | None): The number of the turn running now.
        last_event_id (int): The number of the session's last event (its kept ACP updates and results), 0 before any.
        title (None | str): The name the member gave the session (`PATCH /v1/sessions/{session_id}`), or else the
            member's message of the turn that titled it, on one line, cut to its first 120 characters (code points). Null
            until a turn titles it.
        last_active_at (datetime.datetime): When the session's last event was kept; when it was opened, before any.
        archived (bool): Whether the member archived it (`PATCH /v1/sessions/{session_id}`).
    """

    workspace_id: str
    session_id: str
    driver: str
    model: str
    models: HostedSessionModels
    status: str
    created_at: datetime.datetime
    running_turn: int | None
    last_event_id: int
    title: None | str
    last_active_at: datetime.datetime
    archived: bool
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        workspace_id = self.workspace_id

        session_id = self.session_id

        driver = self.driver

        model = self.model

        models = self.models.to_dict()

        status = self.status

        created_at = self.created_at.isoformat()

        running_turn: int | None
        running_turn = self.running_turn

        last_event_id = self.last_event_id

        title: None | str
        title = self.title

        last_active_at = self.last_active_at.isoformat()

        archived = self.archived

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "workspace_id": workspace_id,
                "session_id": session_id,
                "driver": driver,
                "model": model,
                "models": models,
                "status": status,
                "created_at": created_at,
                "running_turn": running_turn,
                "last_event_id": last_event_id,
                "title": title,
                "last_active_at": last_active_at,
                "archived": archived,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.hosted_session_models import HostedSessionModels

        d = dict(src_dict)
        workspace_id = d.pop("workspace_id")

        session_id = d.pop("session_id")

        driver = d.pop("driver")

        model = d.pop("model")

        models = HostedSessionModels.from_dict(d.pop("models"))

        status = d.pop("status")

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        def _parse_running_turn(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        running_turn = _parse_running_turn(d.pop("running_turn"))

        last_event_id = d.pop("last_event_id")

        def _parse_title(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        title = _parse_title(d.pop("title"))

        last_active_at = datetime.datetime.fromisoformat(d.pop("last_active_at"))

        archived = d.pop("archived")

        hosted_session = cls(
            workspace_id=workspace_id,
            session_id=session_id,
            driver=driver,
            model=model,
            models=models,
            status=status,
            created_at=created_at,
            running_turn=running_turn,
            last_event_id=last_event_id,
            title=title,
            last_active_at=last_active_at,
            archived=archived,
        )

        hosted_session.additional_properties = d
        return hosted_session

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

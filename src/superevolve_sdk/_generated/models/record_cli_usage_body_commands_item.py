from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar
from uuid import UUID

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.record_cli_usage_body_commands_item_requests_item import (
        RecordCliUsageBodyCommandsItemRequestsItem,
    )


T = TypeVar("T", bound="RecordCliUsageBodyCommandsItem")


@_attrs_define
class RecordCliUsageBodyCommandsItem:
    """
    Attributes:
        event_id (UUID): A random UUID v4, the same when the command is sent again
        command (str): The command's name, such as `eval run`
        exit_code (int):
        started_at (datetime.datetime):
        duration_ms (int):
        client (str): The agent se ran under, `terminal`, or `other`
        cli_version (str):
        help_ (bool | Unset): Whether it only showed its help Default: False.
        error_code (str | Unset): Only of a command that failed
        conversation (str | Unset): A digest that groups the commands of one conversation of the agent
        requests (list[RecordCliUsageBodyCommandsItemRequestsItem] | Unset): The requests it made, one entry for each
            route
    """

    event_id: UUID
    command: str
    exit_code: int
    started_at: datetime.datetime
    duration_ms: int
    client: str
    cli_version: str
    help_: bool | Unset = False
    error_code: str | Unset = UNSET
    conversation: str | Unset = UNSET
    requests: list[RecordCliUsageBodyCommandsItemRequestsItem] | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        event_id = str(self.event_id)

        command = self.command

        exit_code = self.exit_code

        started_at = self.started_at.isoformat()

        duration_ms = self.duration_ms

        client = self.client

        cli_version = self.cli_version

        help_ = self.help_

        error_code = self.error_code

        conversation = self.conversation

        requests: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.requests, Unset):
            requests = []
            for requests_item_data in self.requests:
                requests_item = requests_item_data.to_dict()
                requests.append(requests_item)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "event_id": event_id,
                "command": command,
                "exit_code": exit_code,
                "started_at": started_at,
                "duration_ms": duration_ms,
                "client": client,
                "cli_version": cli_version,
            }
        )
        if help_ is not UNSET:
            field_dict["help"] = help_
        if error_code is not UNSET:
            field_dict["error_code"] = error_code
        if conversation is not UNSET:
            field_dict["conversation"] = conversation
        if requests is not UNSET:
            field_dict["requests"] = requests

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.record_cli_usage_body_commands_item_requests_item import (
            RecordCliUsageBodyCommandsItemRequestsItem,
        )

        d = dict(src_dict)
        event_id = UUID(d.pop("event_id"))

        command = d.pop("command")

        exit_code = d.pop("exit_code")

        started_at = datetime.datetime.fromisoformat(d.pop("started_at"))

        duration_ms = d.pop("duration_ms")

        client = d.pop("client")

        cli_version = d.pop("cli_version")

        help_ = d.pop("help", UNSET)

        error_code = d.pop("error_code", UNSET)

        conversation = d.pop("conversation", UNSET)

        _requests = d.pop("requests", UNSET)
        requests: list[RecordCliUsageBodyCommandsItemRequestsItem] | Unset = UNSET
        if _requests is not UNSET:
            requests = []
            for requests_item_data in _requests:
                requests_item = RecordCliUsageBodyCommandsItemRequestsItem.from_dict(
                    requests_item_data
                )

                requests.append(requests_item)

        record_cli_usage_body_commands_item = cls(
            event_id=event_id,
            command=command,
            exit_code=exit_code,
            started_at=started_at,
            duration_ms=duration_ms,
            client=client,
            cli_version=cli_version,
            help_=help_,
            error_code=error_code,
            conversation=conversation,
            requests=requests,
        )

        return record_cli_usage_body_commands_item

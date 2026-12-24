from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define

if TYPE_CHECKING:
    from ..models.record_cli_usage_body_commands_item import (
        RecordCliUsageBodyCommandsItem,
    )


T = TypeVar("T", bound="RecordCliUsageBody")


@_attrs_define
class RecordCliUsageBody:
    """
    Attributes:
        commands (list[RecordCliUsageBodyCommandsItem]):
    """

    commands: list[RecordCliUsageBodyCommandsItem]

    def to_dict(self) -> dict[str, Any]:
        commands = []
        for commands_item_data in self.commands:
            commands_item = commands_item_data.to_dict()
            commands.append(commands_item)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "commands": commands,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.record_cli_usage_body_commands_item import (
            RecordCliUsageBodyCommandsItem,
        )

        d = dict(src_dict)
        commands = []
        _commands = d.pop("commands")
        for commands_item_data in _commands:
            commands_item = RecordCliUsageBodyCommandsItem.from_dict(commands_item_data)

            commands.append(commands_item)

        record_cli_usage_body = cls(
            commands=commands,
        )

        return record_cli_usage_body

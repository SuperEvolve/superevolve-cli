from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.tool_details_example_input import ToolDetailsExampleInput
    from ..models.tool_details_input_schema import ToolDetailsInputSchema
    from ..models.tool_details_last_call_type_0 import ToolDetailsLastCallType0
    from ..models.tool_summary import ToolSummary


T = TypeVar("T", bound="ToolDetails")


@_attrs_define
class ToolDetails:
    """
    Attributes:
        name (str):
        title (str):
        description (str):
        platform (str):
        category (str):
        max_charge_micro_credits (int):
        price_micro_credits (int):
        workspace_id (str):
        input_schema (ToolDetailsInputSchema): JSON Schema of the public input object.
        output_fields (list[str]):
        tags (list[str]):
        related (list[ToolSummary]):
        output (str | Unset):
        limits (str | Unset):
        example_input (ToolDetailsExampleInput | Unset):
        last_call (None | ToolDetailsLastCallType0 | Unset): This caller's last direct, non-running request here. Null
            means no observations.
    """

    name: str
    title: str
    description: str
    platform: str
    category: str
    max_charge_micro_credits: int
    price_micro_credits: int
    workspace_id: str
    input_schema: ToolDetailsInputSchema
    output_fields: list[str]
    tags: list[str]
    related: list[ToolSummary]
    output: str | Unset = UNSET
    limits: str | Unset = UNSET
    example_input: ToolDetailsExampleInput | Unset = UNSET
    last_call: None | ToolDetailsLastCallType0 | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.tool_details_last_call_type_0 import ToolDetailsLastCallType0

        name = self.name

        title = self.title

        description = self.description

        platform = self.platform

        category = self.category

        max_charge_micro_credits = self.max_charge_micro_credits

        price_micro_credits = self.price_micro_credits

        workspace_id = self.workspace_id

        input_schema = self.input_schema.to_dict()

        output_fields = self.output_fields

        tags = self.tags

        related = []
        for related_item_data in self.related:
            related_item = related_item_data.to_dict()
            related.append(related_item)

        output = self.output

        limits = self.limits

        example_input: dict[str, Any] | Unset = UNSET
        if not isinstance(self.example_input, Unset):
            example_input = self.example_input.to_dict()

        last_call: dict[str, Any] | None | Unset
        if isinstance(self.last_call, Unset):
            last_call = UNSET
        elif isinstance(self.last_call, ToolDetailsLastCallType0):
            last_call = self.last_call.to_dict()
        else:
            last_call = self.last_call

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "title": title,
                "description": description,
                "platform": platform,
                "category": category,
                "max_charge_micro_credits": max_charge_micro_credits,
                "price_micro_credits": price_micro_credits,
                "workspace_id": workspace_id,
                "input_schema": input_schema,
                "output_fields": output_fields,
                "tags": tags,
                "related": related,
            }
        )
        if output is not UNSET:
            field_dict["output"] = output
        if limits is not UNSET:
            field_dict["limits"] = limits
        if example_input is not UNSET:
            field_dict["example_input"] = example_input
        if last_call is not UNSET:
            field_dict["last_call"] = last_call

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.tool_details_example_input import ToolDetailsExampleInput
        from ..models.tool_details_input_schema import ToolDetailsInputSchema
        from ..models.tool_details_last_call_type_0 import ToolDetailsLastCallType0
        from ..models.tool_summary import ToolSummary

        d = dict(src_dict)
        name = d.pop("name")

        title = d.pop("title")

        description = d.pop("description")

        platform = d.pop("platform")

        category = d.pop("category")

        max_charge_micro_credits = d.pop("max_charge_micro_credits")

        price_micro_credits = d.pop("price_micro_credits")

        workspace_id = d.pop("workspace_id")

        input_schema = ToolDetailsInputSchema.from_dict(d.pop("input_schema"))

        output_fields = cast(list[str], d.pop("output_fields"))

        tags = cast(list[str], d.pop("tags"))

        related = []
        _related = d.pop("related")
        for related_item_data in _related:
            related_item = ToolSummary.from_dict(related_item_data)

            related.append(related_item)

        output = d.pop("output", UNSET)

        limits = d.pop("limits", UNSET)

        _example_input = d.pop("example_input", UNSET)
        example_input: ToolDetailsExampleInput | Unset
        if isinstance(_example_input, Unset):
            example_input = UNSET
        else:
            example_input = ToolDetailsExampleInput.from_dict(_example_input)

        def _parse_last_call(data: object) -> None | ToolDetailsLastCallType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                last_call_type_0 = ToolDetailsLastCallType0.from_dict(data)

                return last_call_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | ToolDetailsLastCallType0 | Unset, data)

        last_call = _parse_last_call(d.pop("last_call", UNSET))

        tool_details = cls(
            name=name,
            title=title,
            description=description,
            platform=platform,
            category=category,
            max_charge_micro_credits=max_charge_micro_credits,
            price_micro_credits=price_micro_credits,
            workspace_id=workspace_id,
            input_schema=input_schema,
            output_fields=output_fields,
            tags=tags,
            related=related,
            output=output,
            limits=limits,
            example_input=example_input,
            last_call=last_call,
        )

        tool_details.additional_properties = d
        return tool_details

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

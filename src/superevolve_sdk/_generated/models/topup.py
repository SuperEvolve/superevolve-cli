from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.topup_next_action_type_1 import TopupNextActionType1
    from ..models.topup_next_action_type_2 import TopupNextActionType2
    from ..models.topup_next_action_type_3 import TopupNextActionType3


T = TypeVar("T", bound="Topup")


@_attrs_define
class Topup:
    """
    Attributes:
        topup_id (str):
        method (str):
        amount_minor (int):
        currency (str):
        credited_micro_credits (int): Credits added when the checkout is paid, fixed when the order was created
        status (str): `paid` is final and may follow `expired` or `failed` when the provider confirms a payment late.
        next_action (None | TopupNextActionType1 | TopupNextActionType2 | TopupNextActionType3): Passed through from the
            payment service checkout when it was created. `null` when the payment service has not created the checkout yet
            (an earlier create call answered 502; retry the create call with the same idempotency_key), or when the checkout
            was no longer pending by the time it was created. Act on it only while `status` is `pending`. Kinds are added
            over time: a client that does not know one cannot act on it (the last branch).
        created_at (datetime.datetime):
        expires_at (datetime.datetime | None): From the payment service checkout; `null` while the checkout is not
            created
        paid_at (datetime.datetime | None):
    """

    topup_id: str
    method: str
    amount_minor: int
    currency: str
    credited_micro_credits: int
    status: str
    next_action: (
        None | TopupNextActionType1 | TopupNextActionType2 | TopupNextActionType3
    )
    created_at: datetime.datetime
    expires_at: datetime.datetime | None
    paid_at: datetime.datetime | None
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.topup_next_action_type_1 import TopupNextActionType1
        from ..models.topup_next_action_type_2 import TopupNextActionType2
        from ..models.topup_next_action_type_3 import TopupNextActionType3

        topup_id = self.topup_id

        method = self.method

        amount_minor = self.amount_minor

        currency = self.currency

        credited_micro_credits = self.credited_micro_credits

        status = self.status

        next_action: dict[str, Any] | None
        if (
            isinstance(self.next_action, TopupNextActionType1)
            or isinstance(self.next_action, TopupNextActionType2)
            or isinstance(self.next_action, TopupNextActionType3)
        ):
            next_action = self.next_action.to_dict()
        else:
            next_action = self.next_action

        created_at = self.created_at.isoformat()

        expires_at: None | str
        if isinstance(self.expires_at, datetime.datetime):
            expires_at = self.expires_at.isoformat()
        else:
            expires_at = self.expires_at

        paid_at: None | str
        if isinstance(self.paid_at, datetime.datetime):
            paid_at = self.paid_at.isoformat()
        else:
            paid_at = self.paid_at

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "topup_id": topup_id,
                "method": method,
                "amount_minor": amount_minor,
                "currency": currency,
                "credited_micro_credits": credited_micro_credits,
                "status": status,
                "next_action": next_action,
                "created_at": created_at,
                "expires_at": expires_at,
                "paid_at": paid_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.topup_next_action_type_1 import TopupNextActionType1
        from ..models.topup_next_action_type_2 import TopupNextActionType2
        from ..models.topup_next_action_type_3 import TopupNextActionType3

        d = dict(src_dict)
        topup_id = d.pop("topup_id")

        method = d.pop("method")

        amount_minor = d.pop("amount_minor")

        currency = d.pop("currency")

        credited_micro_credits = d.pop("credited_micro_credits")

        status = d.pop("status")

        def _parse_next_action(
            data: object,
        ) -> None | TopupNextActionType1 | TopupNextActionType2 | TopupNextActionType3:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                next_action_type_1 = TopupNextActionType1.from_dict(data)

                return next_action_type_1
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                next_action_type_2 = TopupNextActionType2.from_dict(data)

                return next_action_type_2
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                next_action_type_3 = TopupNextActionType3.from_dict(data)

                return next_action_type_3
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(
                None
                | TopupNextActionType1
                | TopupNextActionType2
                | TopupNextActionType3,
                data,
            )

        next_action = _parse_next_action(d.pop("next_action"))

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        def _parse_expires_at(data: object) -> datetime.datetime | None:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                expires_at_type_0 = datetime.datetime.fromisoformat(data)

                return expires_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None, data)

        expires_at = _parse_expires_at(d.pop("expires_at"))

        def _parse_paid_at(data: object) -> datetime.datetime | None:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                paid_at_type_0 = datetime.datetime.fromisoformat(data)

                return paid_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None, data)

        paid_at = _parse_paid_at(d.pop("paid_at"))

        topup = cls(
            topup_id=topup_id,
            method=method,
            amount_minor=amount_minor,
            currency=currency,
            credited_micro_credits=credited_micro_credits,
            status=status,
            next_action=next_action,
            created_at=created_at,
            expires_at=expires_at,
            paid_at=paid_at,
        )

        topup.additional_properties = d
        return topup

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

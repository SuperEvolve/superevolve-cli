from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define

from ..models.create_topup_request_method import CreateTopupRequestMethod

T = TypeVar("T", bound="CreateTopupRequest")


@_attrs_define
class CreateTopupRequest:
    """
    Attributes:
        method (CreateTopupRequestMethod):
        amount_minor (int): In the currency's smallest unit (fen for CNY, cents for USD)
        currency (str): ISO 4217; `alipay` and `wechat_pay` accept CNY only. A currency without a top-up price in effect
            is `currency_not_offered`.
        return_url (str): Where the payer lands after paying on a redirect page; a page of one of the trusted websites
        idempotency_key (str):
    """

    method: CreateTopupRequestMethod
    amount_minor: int
    currency: str
    return_url: str
    idempotency_key: str

    def to_dict(self) -> dict[str, Any]:
        method = self.method.value

        amount_minor = self.amount_minor

        currency = self.currency

        return_url = self.return_url

        idempotency_key = self.idempotency_key

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "method": method,
                "amount_minor": amount_minor,
                "currency": currency,
                "return_url": return_url,
                "idempotency_key": idempotency_key,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        method = CreateTopupRequestMethod(d.pop("method"))

        amount_minor = d.pop("amount_minor")

        currency = d.pop("currency")

        return_url = d.pop("return_url")

        idempotency_key = d.pop("idempotency_key")

        create_topup_request = cls(
            method=method,
            amount_minor=amount_minor,
            currency=currency,
            return_url=return_url,
            idempotency_key=idempotency_key,
        )

        return create_topup_request

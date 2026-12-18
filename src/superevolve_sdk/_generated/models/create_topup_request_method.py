from enum import StrEnum


class CreateTopupRequestMethod(StrEnum):
    ALIPAY = "alipay"
    STRIPE = "stripe"
    WECHAT_PAY = "wechat_pay"

    def __str__(self) -> str:
        return str(self.value)

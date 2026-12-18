from enum import StrEnum


class LegalAcceptanceRequestMethod(StrEnum):
    EMAIL_OTP = "email-otp"
    GITHUB = "github"
    GOOGLE = "google"

    def __str__(self) -> str:
        return str(self.value)

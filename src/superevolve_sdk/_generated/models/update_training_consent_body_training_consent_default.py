from enum import StrEnum


class UpdateTrainingConsentBodyTrainingConsentDefault(StrEnum):
    CROSS_TENANT_SCRUBBED = "cross_tenant_scrubbed"
    TENANT_ONLY = "tenant_only"

    def __str__(self) -> str:
        return str(self.value)

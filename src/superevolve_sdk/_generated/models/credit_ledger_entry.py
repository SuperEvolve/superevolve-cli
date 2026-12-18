from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="CreditLedgerEntry")


@_attrs_define
class CreditLedgerEntry:
    """One change to the account's balance. What a charge cost the platform is internal and not shown.

    Attributes:
        workspace_id (None | str): The workspace the charged usage was for: a job sandbox's job's, a hosted session's
            (its model calls), or an evaluation run's; null when no one workspace owns it (a top-up, a member sandbox's time
            and its model calls outside a session).
        entry_id (str):
        sequence (int): 1, 2, 3, ... per account, the order the entries were written
        topup_id (None | str):
        session_id (None | str): The hosted session whose turn made the model call charged, when the call named one the
            session service confirmed (the model gateway's `/s/<session id>` entry); else null.
        user_id (None | str): The member whose sandbox made the model call charged; else null.
        charge_type (str):
        delta_available_micro (int):
        available_after_micro (int): The balance right after this entry; below zero when a real-time charge ran past the
            balance
        charged_micro_credits (int):
        created_at (datetime.datetime):
        eval_run_id (str | Unset): Evaluation charged for this line, when applicable.
        job_id (str | Unset): Authoring job or evolution run that incurred this direct model or sandbox charge.
    """

    workspace_id: None | str
    entry_id: str
    sequence: int
    topup_id: None | str
    session_id: None | str
    user_id: None | str
    charge_type: str
    delta_available_micro: int
    available_after_micro: int
    charged_micro_credits: int
    created_at: datetime.datetime
    eval_run_id: str | Unset = UNSET
    job_id: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        workspace_id: None | str
        workspace_id = self.workspace_id

        entry_id = self.entry_id

        sequence = self.sequence

        topup_id: None | str
        topup_id = self.topup_id

        session_id: None | str
        session_id = self.session_id

        user_id: None | str
        user_id = self.user_id

        charge_type = self.charge_type

        delta_available_micro = self.delta_available_micro

        available_after_micro = self.available_after_micro

        charged_micro_credits = self.charged_micro_credits

        created_at = self.created_at.isoformat()

        eval_run_id = self.eval_run_id

        job_id = self.job_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "workspace_id": workspace_id,
                "entry_id": entry_id,
                "sequence": sequence,
                "topup_id": topup_id,
                "session_id": session_id,
                "user_id": user_id,
                "charge_type": charge_type,
                "delta_available_micro": delta_available_micro,
                "available_after_micro": available_after_micro,
                "charged_micro_credits": charged_micro_credits,
                "created_at": created_at,
            }
        )
        if eval_run_id is not UNSET:
            field_dict["eval_run_id"] = eval_run_id
        if job_id is not UNSET:
            field_dict["job_id"] = job_id

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)

        def _parse_workspace_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        workspace_id = _parse_workspace_id(d.pop("workspace_id"))

        entry_id = d.pop("entry_id")

        sequence = d.pop("sequence")

        def _parse_topup_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        topup_id = _parse_topup_id(d.pop("topup_id"))

        def _parse_session_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        session_id = _parse_session_id(d.pop("session_id"))

        def _parse_user_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        user_id = _parse_user_id(d.pop("user_id"))

        charge_type = d.pop("charge_type")

        delta_available_micro = d.pop("delta_available_micro")

        available_after_micro = d.pop("available_after_micro")

        charged_micro_credits = d.pop("charged_micro_credits")

        created_at = datetime.datetime.fromisoformat(d.pop("created_at"))

        eval_run_id = d.pop("eval_run_id", UNSET)

        job_id = d.pop("job_id", UNSET)

        credit_ledger_entry = cls(
            workspace_id=workspace_id,
            entry_id=entry_id,
            sequence=sequence,
            topup_id=topup_id,
            session_id=session_id,
            user_id=user_id,
            charge_type=charge_type,
            delta_available_micro=delta_available_micro,
            available_after_micro=available_after_micro,
            charged_micro_credits=charged_micro_credits,
            created_at=created_at,
            eval_run_id=eval_run_id,
            job_id=job_id,
        )

        credit_ledger_entry.additional_properties = d
        return credit_ledger_entry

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

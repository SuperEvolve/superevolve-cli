from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.acceptance_harness_save_type_1 import AcceptanceHarnessSaveType1
    from ..models.acceptance_version import AcceptanceVersion


T = TypeVar("T", bound="Acceptance")


@_attrs_define
class Acceptance:
    """A new version put beside the version in use: molt's evaluations of the two on the frozen acceptance split, asked for
    when it was submitted; their scores once both succeeded, never changed after; and who decided. `submitted_by` and
    `decided_by` are a member's platform user id, or `api_key:<key id>` for a key (an account API key, or a member
    sandbox's); a key needs approval permission to approve a version.

        Attributes:
            acceptance_id (str):
            scenario_id (str):
            benchmark_version_id (str): The benchmark version both were evaluated on (a `version_id` of `listBenchmarks`):
                the latest version of the scenario's benchmark when it was submitted
            split (str):
            mode (str):
            holdout_verified (bool): A training-only comparison never establishes held-out performance.
            candidate (AcceptanceVersion):
            current (AcceptanceVersion):
            delta (float | None): The candidate's score minus the current version's; null until both scores are in, and for
                good when it failed or was withdrawn before
            bundle_sha256 (str): The digest the candidate's bundle is served under
            state (str): `evaluating`: molt is evaluating the two on the selected split; `pending`: both scores are in,
                waiting to be approved; `approved`: molt made the candidate the version in use; `rejected`: with the reason in
                `note`, also when withdrawn while evaluating (then without scores); `failed`: an evaluation failed or could not
                be put side by side, with why in `error`. `rejected` and `failed` are final: the scenario takes a new submission
            error (None | str): Why it failed (which version, and what molt answered); null unless failed
            harness_save (AcceptanceHarnessSaveType1 | None): For a scenario started from a named harness: after approval,
                molt saves the approved snapshot's source files as the harness's next version in SuperEval. `pending` while it
                saves (with `code`, the last outage it is retrying through), `saved` with the version, `failed` with SuperEval's
                refusal code. Null when there is nothing to save. The save never changes the approval or the version in use.
            submitted_by (str):
            submitted_at (datetime.datetime):
            decided_by (None | str):
            decided_at (datetime.datetime | None):
            note (None | str):
            session_id (None | str): The hosted session it was submitted from (X-Session-Id); null when it was submitted
                from none
            judge_model (None | str | Unset): The platform judge fixed for both versions in this comparison.
    """

    acceptance_id: str
    scenario_id: str
    benchmark_version_id: str
    split: str
    mode: str
    holdout_verified: bool
    candidate: AcceptanceVersion
    current: AcceptanceVersion
    delta: float | None
    bundle_sha256: str
    state: str
    error: None | str
    harness_save: AcceptanceHarnessSaveType1 | None
    submitted_by: str
    submitted_at: datetime.datetime
    decided_by: None | str
    decided_at: datetime.datetime | None
    note: None | str
    session_id: None | str
    judge_model: None | str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.acceptance_harness_save_type_1 import AcceptanceHarnessSaveType1

        acceptance_id = self.acceptance_id

        scenario_id = self.scenario_id

        benchmark_version_id = self.benchmark_version_id

        split = self.split

        mode = self.mode

        holdout_verified = self.holdout_verified

        candidate = self.candidate.to_dict()

        current = self.current.to_dict()

        delta: float | None
        delta = self.delta

        bundle_sha256 = self.bundle_sha256

        state = self.state

        error: None | str
        error = self.error

        harness_save: dict[str, Any] | None
        if isinstance(self.harness_save, AcceptanceHarnessSaveType1):
            harness_save = self.harness_save.to_dict()
        else:
            harness_save = self.harness_save

        submitted_by = self.submitted_by

        submitted_at = self.submitted_at.isoformat()

        decided_by: None | str
        decided_by = self.decided_by

        decided_at: None | str
        if isinstance(self.decided_at, datetime.datetime):
            decided_at = self.decided_at.isoformat()
        else:
            decided_at = self.decided_at

        note: None | str
        note = self.note

        session_id: None | str
        session_id = self.session_id

        judge_model: None | str | Unset
        if isinstance(self.judge_model, Unset):
            judge_model = UNSET
        else:
            judge_model = self.judge_model

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "acceptance_id": acceptance_id,
                "scenario_id": scenario_id,
                "benchmark_version_id": benchmark_version_id,
                "split": split,
                "mode": mode,
                "holdout_verified": holdout_verified,
                "candidate": candidate,
                "current": current,
                "delta": delta,
                "bundle_sha256": bundle_sha256,
                "state": state,
                "error": error,
                "harness_save": harness_save,
                "submitted_by": submitted_by,
                "submitted_at": submitted_at,
                "decided_by": decided_by,
                "decided_at": decided_at,
                "note": note,
                "session_id": session_id,
            }
        )
        if judge_model is not UNSET:
            field_dict["judge_model"] = judge_model

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.acceptance_harness_save_type_1 import AcceptanceHarnessSaveType1
        from ..models.acceptance_version import AcceptanceVersion

        d = dict(src_dict)
        acceptance_id = d.pop("acceptance_id")

        scenario_id = d.pop("scenario_id")

        benchmark_version_id = d.pop("benchmark_version_id")

        split = d.pop("split")

        mode = d.pop("mode")

        holdout_verified = d.pop("holdout_verified")

        candidate = AcceptanceVersion.from_dict(d.pop("candidate"))

        current = AcceptanceVersion.from_dict(d.pop("current"))

        def _parse_delta(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        delta = _parse_delta(d.pop("delta"))

        bundle_sha256 = d.pop("bundle_sha256")

        state = d.pop("state")

        def _parse_error(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        error = _parse_error(d.pop("error"))

        def _parse_harness_save(data: object) -> AcceptanceHarnessSaveType1 | None:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                harness_save_type_1 = AcceptanceHarnessSaveType1.from_dict(data)

                return harness_save_type_1
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(AcceptanceHarnessSaveType1 | None, data)

        harness_save = _parse_harness_save(d.pop("harness_save"))

        submitted_by = d.pop("submitted_by")

        submitted_at = datetime.datetime.fromisoformat(d.pop("submitted_at"))

        def _parse_decided_by(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        decided_by = _parse_decided_by(d.pop("decided_by"))

        def _parse_decided_at(data: object) -> datetime.datetime | None:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                decided_at_type_0 = datetime.datetime.fromisoformat(data)

                return decided_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None, data)

        decided_at = _parse_decided_at(d.pop("decided_at"))

        def _parse_note(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        note = _parse_note(d.pop("note"))

        def _parse_session_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        session_id = _parse_session_id(d.pop("session_id"))

        def _parse_judge_model(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        judge_model = _parse_judge_model(d.pop("judge_model", UNSET))

        acceptance = cls(
            acceptance_id=acceptance_id,
            scenario_id=scenario_id,
            benchmark_version_id=benchmark_version_id,
            split=split,
            mode=mode,
            holdout_verified=holdout_verified,
            candidate=candidate,
            current=current,
            delta=delta,
            bundle_sha256=bundle_sha256,
            state=state,
            error=error,
            harness_save=harness_save,
            submitted_by=submitted_by,
            submitted_at=submitted_at,
            decided_by=decided_by,
            decided_at=decided_at,
            note=note,
            session_id=session_id,
            judge_model=judge_model,
        )

        acceptance.additional_properties = d
        return acceptance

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

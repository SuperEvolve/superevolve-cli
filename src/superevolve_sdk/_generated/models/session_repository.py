from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="SessionRepository")


@_attrs_define
class SessionRepository:
    """
    Attributes:
        root (str): Where a published file is: `conversation`, the conversation's own directory, where the agent works
            and uploads land; `member`, the member's own folder `/root/files`, which every conversation of the member
            shares.
        path (str): Relative to the root, with `/`; empty when the root itself is the repository.
        remote (str): Where it was cloned from (its origin), without any user name or password in it.
        commit (str): The commit its published files differ from (HEAD's merge base with its upstream).
        tracked (int): How many files git tracks in it.
    """

    root: str
    path: str
    remote: str
    commit: str
    tracked: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        root = self.root

        path = self.path

        remote = self.remote

        commit = self.commit

        tracked = self.tracked

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "root": root,
                "path": path,
                "remote": remote,
                "commit": commit,
                "tracked": tracked,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        root = d.pop("root")

        path = d.pop("path")

        remote = d.pop("remote")

        commit = d.pop("commit")

        tracked = d.pop("tracked")

        session_repository = cls(
            root=root,
            path=path,
            remote=remote,
            commit=commit,
            tracked=tracked,
        )

        session_repository.additional_properties = d
        return session_repository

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

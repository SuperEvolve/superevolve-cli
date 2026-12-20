from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="BenchmarkDisplayMetadata")


@_attrs_define
class BenchmarkDisplayMetadata:
    """How the plaza shows a version, as its uploader stated it. Text only; `homepage` is an http(s) URL.

    Attributes:
        namespace (str | Unset):
        title (str | Unset):
        title_zh (str | Unset):
        domain (str | Unset):
        source_label (str | Unset):
        authors (list[str] | Unset):
        license_ (str | Unset):
        tags (list[str] | Unset):
        homepage (str | Unset): An http or https URL; any other scheme is refused.
    """

    namespace: str | Unset = UNSET
    title: str | Unset = UNSET
    title_zh: str | Unset = UNSET
    domain: str | Unset = UNSET
    source_label: str | Unset = UNSET
    authors: list[str] | Unset = UNSET
    license_: str | Unset = UNSET
    tags: list[str] | Unset = UNSET
    homepage: str | Unset = UNSET

    def to_dict(self) -> dict[str, Any]:
        namespace = self.namespace

        title = self.title

        title_zh = self.title_zh

        domain = self.domain

        source_label = self.source_label

        authors: list[str] | Unset = UNSET
        if not isinstance(self.authors, Unset):
            authors = self.authors

        license_ = self.license_

        tags: list[str] | Unset = UNSET
        if not isinstance(self.tags, Unset):
            tags = self.tags

        homepage = self.homepage

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if namespace is not UNSET:
            field_dict["namespace"] = namespace
        if title is not UNSET:
            field_dict["title"] = title
        if title_zh is not UNSET:
            field_dict["title_zh"] = title_zh
        if domain is not UNSET:
            field_dict["domain"] = domain
        if source_label is not UNSET:
            field_dict["source_label"] = source_label
        if authors is not UNSET:
            field_dict["authors"] = authors
        if license_ is not UNSET:
            field_dict["license"] = license_
        if tags is not UNSET:
            field_dict["tags"] = tags
        if homepage is not UNSET:
            field_dict["homepage"] = homepage

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        namespace = d.pop("namespace", UNSET)

        title = d.pop("title", UNSET)

        title_zh = d.pop("title_zh", UNSET)

        domain = d.pop("domain", UNSET)

        source_label = d.pop("source_label", UNSET)

        authors = cast(list[str], d.pop("authors", UNSET))

        license_ = d.pop("license", UNSET)

        tags = cast(list[str], d.pop("tags", UNSET))

        homepage = d.pop("homepage", UNSET)

        benchmark_display_metadata = cls(
            namespace=namespace,
            title=title,
            title_zh=title_zh,
            domain=domain,
            source_label=source_label,
            authors=authors,
            license_=license_,
            tags=tags,
            homepage=homepage,
        )

        return benchmark_display_metadata

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.sign_in_options_legal import SignInOptionsLegal


T = TypeVar("T", bound="SignInOptions")


@_attrs_define
class SignInOptions:
    """
    Attributes:
        email_code (bool): Sign-in by a code sent to an email address
        google (bool):
        github (bool):
        captcha_site_key (None | str): Cloudflare Turnstile's site key; a request for an email code carries the check's
            token in `x-captcha-response`. null when there is no check.
        legal (SignInOptionsLegal):
    """

    email_code: bool
    google: bool
    github: bool
    captcha_site_key: None | str
    legal: SignInOptionsLegal
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        email_code = self.email_code

        google = self.google

        github = self.github

        captcha_site_key: None | str
        captcha_site_key = self.captcha_site_key

        legal = self.legal.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "email_code": email_code,
                "google": google,
                "github": github,
                "captcha_site_key": captcha_site_key,
                "legal": legal,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.sign_in_options_legal import SignInOptionsLegal

        d = dict(src_dict)
        email_code = d.pop("email_code")

        google = d.pop("google")

        github = d.pop("github")

        def _parse_captcha_site_key(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        captcha_site_key = _parse_captcha_site_key(d.pop("captcha_site_key"))

        legal = SignInOptionsLegal.from_dict(d.pop("legal"))

        sign_in_options = cls(
            email_code=email_code,
            google=google,
            github=github,
            captcha_site_key=captcha_site_key,
            legal=legal,
        )

        sign_in_options.additional_properties = d
        return sign_in_options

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

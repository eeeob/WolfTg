"""Annotated types that validate phone numbers, region codes and Telegram OTP codes."""

from __future__ import annotations as _annotations

from typing import Annotated, TypeAlias
from pydantic import AfterValidator

from pytrove.typings import PhoneNumber, RegionCode

import pytrove as _ut

# parse_phone يتحقق ويعيد الرقم بصيغة E.164 (`0014155552671` → `+14155552671`)
ValidPhoneNumber: TypeAlias = Annotated[PhoneNumber, AfterValidator(_ut.parse_phone)]
ValidRegionCode: TypeAlias = Annotated[
    RegionCode,
    AfterValidator(
        lambda v: (
            v.lower()
            if v.lower() in _ut.get_countries()
            else _ut.validation(False, ValueError("Invalid country code"))
        )
    ),
]
ValidTgOtpCode: TypeAlias = Annotated[
    str,
    AfterValidator(
        lambda v: (
            _ut.clean_spaces(v)
            if _ut.is_tg_otp_code(v, remove_spaces=True)
            else _ut.validation(False, ValueError("Invalid OTP code"))
        )
    ),
]


__all__ = (
    "ValidPhoneNumber",
    "ValidRegionCode",
    "ValidTgOtpCode",
)

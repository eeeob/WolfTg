from __future__ import annotations as _annotations
import pytest
from pydantic import ValidationError

from WolfTg.methods import GetCodeAccount, BuyAccount, SetCodeAccount


# --- phone numbers -------------------------------------------------------


@pytest.mark.parametrize(
    "value", ["+14155552671", "0014155552671", "14155552671", "+1 415-555-2671"]
)
def test_valid_phone_number_is_normalized_to_e164(value: str) -> None:
    """Regression: numbers were validated but sent as typed instead of in E.164."""
    assert GetCodeAccount(phone_number=value).phone_number == "+14155552671"


@pytest.mark.parametrize("value", ["not-a-phone", "", "12", "+9999999999999999"])
def test_invalid_phone_number_is_rejected(value: str) -> None:
    with pytest.raises(ValidationError):
        GetCodeAccount(phone_number=value)


# --- region codes --------------------------------------------------------


def test_valid_region_code_is_lowercased() -> None:
    method = BuyAccount(country_code="US", section="active")
    assert method.country_code == "us"


@pytest.mark.parametrize("value", ["ZZ", "", "USA", "1"])
def test_invalid_region_code_is_rejected(value: str) -> None:
    with pytest.raises(ValidationError):
        BuyAccount(country_code=value, section="active")


# --- OTP codes -----------------------------------------------------------


@pytest.mark.parametrize(
    "raw,expected",
    [("12345", "12345"), ("1 2 3 4 5", "12345"), ("12 345", "12345")],
)
def test_valid_otp_code_is_stripped_of_spaces(raw: str, expected: str) -> None:
    method = SetCodeAccount(phone_number="+14155552671", code=raw)
    assert method.code == expected


@pytest.mark.parametrize("value", ["123", "abcde", "", "1234567890"])
def test_invalid_otp_code_is_rejected(value: str) -> None:
    with pytest.raises(ValidationError):
        SetCodeAccount(phone_number="+14155552671", code=value)


@pytest.mark.parametrize("value", ["١٢٣٤٥", "-1234", "1_234"])
def test_otp_code_must_be_five_ascii_digits(value: str) -> None:
    """pytrove 2.0 made is_tg_otp_code strict; 1.x let these through to the API."""

    with pytest.raises(ValidationError):
        SetCodeAccount(phone_number="+14155552671", code=value)


# --- enum-typed fields ---------------------------------------------------


def test_invalid_enum_value_is_rejected() -> None:
    with pytest.raises(ValidationError):
        BuyAccount(country_code="US", section="not-a-section")

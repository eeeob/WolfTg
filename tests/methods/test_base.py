"""ApiMethod: what it accepts, and what model_dump hands to the request body."""

from __future__ import annotations as _annotations

import pytest
from pydantic import ValidationError

from WolfTg.methods import TgAccountBuy, TgAccountBuySessions


def test_values_are_sent_as_given() -> None:
    """The API validates and normalizes them; the library does not repeat that."""
    dumped = TgAccountBuySessions(
        region_code="US", section="active", session_type="telethon", qty=2
    ).model_dump()

    assert dumped["region_code"] == "US"
    assert dumped["section"] == "active"
    assert dumped["session_type"] == "telethon"


def test_value_outside_the_literal_is_rejected() -> None:
    with pytest.raises(ValidationError):
        TgAccountBuy(region_code="US", section="not-a-section")  # ty: ignore[invalid-argument-type] -- the bad value is the test

"""ApiMethod serialization: what model_dump hands to the request body."""

from __future__ import annotations as _annotations

from WolfTg.methods import BuySessions


def test_enum_values_survive_model_dump() -> None:
    dumped = BuySessions(
        country_code="US", section="active", session_type="telethon", qty=2
    ).model_dump()

    assert dumped["section"] == "active"
    assert dumped["session_type"] == "telethon"
    assert dumped["country_code"] == "us"

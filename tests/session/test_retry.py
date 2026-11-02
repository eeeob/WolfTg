"""Retry loop, rate-limit backoff, and their edge cases."""

from __future__ import annotations as _annotations

from typing import TYPE_CHECKING

import pytest

from WolfTg import Client
from WolfTg.methods import GetBalance
from WolfTg.errors import TooManyRequests

from support import OK_BODY, FakeSession, rate_limited_body

if TYPE_CHECKING:
    from support import SessionFactory


# --- retries guard -------------------------------------------------------


@pytest.mark.parametrize("retries", [0, -1, -100])
async def test_non_positive_retries_is_rejected_not_silently_skipped(
    session_factory: SessionFactory, retries: int
) -> None:
    """Regression: range(1, 0+1) is empty, so the request was never sent and
    the caller got a misleading TimeoutError instead of an error about the
    bad argument."""

    client = Client(api_key="K", session_factory=session_factory(retries=retries))

    with pytest.raises(ValueError, match="retries must be >= 1"):
        await client(GetBalance())

    assert isinstance(client.session, FakeSession)
    assert client.session.calls == 0


async def test_per_call_retries_overrides_session_default(session_factory: SessionFactory) -> None:
    client = Client(api_key="K", session_factory=session_factory(retries=5))

    with pytest.raises(ValueError):
        await client(GetBalance(), retries=0)


# --- rate limiting -------------------------------------------------------


async def test_retries_after_rate_limit_below_threshold(
    session_factory: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    slept: list[float] = []

    async def fake_sleep(s: float) -> None:
        slept.append(s)

    monkeypatch.setattr("asyncio.sleep", fake_sleep)

    client = Client(
        api_key="K",
        session_factory=session_factory(
            responses=[(420, rate_limited_body("2")), (200, OK_BODY)],
            retries=2,
            sleep_threshold=60,
        ),
    )

    result = await client(GetBalance())

    assert result.total == 1.0
    assert slept == [2.0]


async def test_raises_immediately_when_retry_after_exceeds_threshold(
    session_factory: SessionFactory,
) -> None:
    client = Client(
        api_key="K",
        session_factory=session_factory(
            responses=[(420, rate_limited_body("999"))], retries=3, sleep_threshold=60
        ),
    )

    with pytest.raises(TooManyRequests):
        await client(GetBalance())

    assert isinstance(client.session, FakeSession)
    assert client.session.calls == 1

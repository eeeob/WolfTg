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
    """Regression: a non-positive value used to skip sending entirely and end
    in a misleading TimeoutError instead of an error about the bad argument."""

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


async def test_non_numeric_retry_after_raises_too_many_requests(
    session_factory: SessionFactory,
) -> None:
    """Regression: a text wait such as "30" was compared with the number threshold
    and raised TypeError instead of TooManyRequests."""

    client = Client(
        api_key="K",
        session_factory=session_factory(
            responses=[(420, rate_limited_body('"30"'))], retries=3, sleep_threshold=60
        ),
    )

    with pytest.raises(TooManyRequests):
        await client(GetBalance())


async def test_still_rate_limited_after_last_attempt_raises_too_many_requests(
    session_factory: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def no_sleep(s: float) -> None:
        return None

    monkeypatch.setattr("asyncio.sleep", no_sleep)
    client = Client(
        api_key="K",
        session_factory=session_factory(
            responses=[(420, rate_limited_body(1))], retries=2, sleep_threshold=60
        ),
    )

    with pytest.raises(TooManyRequests):
        await client(GetBalance())

    assert isinstance(client.session, FakeSession)
    assert client.session.calls == 2


# --- timeouts ------------------------------------------------------------


async def test_timeout_is_not_retried(session_factory: SessionFactory) -> None:
    """Regression: a timed-out request was sent again, which could repeat a
    purchase the server had already made."""

    class TimingOut(FakeSession):
        async def make_request(self, *args: object, **kwargs: object) -> tuple[int, str]:
            self.calls += 1
            raise TimeoutError

    client = Client(api_key="K", session_factory=lambda c, **kw: TimingOut(c, retries=3, **kw))

    with pytest.raises(TimeoutError, match="GetBalance"):
        await client(GetBalance())

    assert isinstance(client.session, TimingOut)
    assert client.session.calls == 1

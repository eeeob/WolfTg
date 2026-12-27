"""Retry loop, rate-limit backoff, and their edge cases."""

from __future__ import annotations as _annotations

from typing import TYPE_CHECKING

import pytest

from WolfTg import Client
from WolfTg.methods import UserGetBalance
from WolfTg.errors import ApiError, ConnectionFailedError, TooManyRequests

from support import OK_BODY, FakeSession, TimingOutSession, error_body, rate_limited_body

if TYPE_CHECKING:
    from pytrove.typings import Number

    from WolfTg.session import RequestData
    from support import SessionFactory


# --- retries guard -------------------------------------------------------


@pytest.mark.parametrize("retries", [0, -1, -100])
async def test_non_positive_retries_is_rejected_not_silently_skipped(
    session_factory: SessionFactory, retries: int
) -> None:
    """Regression: a non-positive value used to skip sending entirely and end
    in a misleading TimeoutError instead of an error about the bad argument."""

    client = Client(api_key="K", session_factory=session_factory(), retries=retries)

    with pytest.raises(ValueError, match="retries must be >= 1"):
        await client(UserGetBalance())

    assert isinstance(client.session, FakeSession)
    assert client.session.calls == 0


async def test_per_call_retries_overrides_the_client(session_factory: SessionFactory) -> None:
    client = Client(api_key="K", session_factory=session_factory(), retries=5)

    with pytest.raises(ValueError):
        await client(UserGetBalance(), retries=0)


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
        session_factory=session_factory([(429, rate_limited_body(2)), (200, OK_BODY)]),
        retries=2,
        sleep_threshold=60,
    )

    result = await client(UserGetBalance())

    assert result.total == 1.0
    assert slept == [2]


async def test_raises_immediately_when_retry_after_exceeds_threshold(
    session_factory: SessionFactory,
) -> None:
    client = Client(
        api_key="K",
        session_factory=session_factory([(429, rate_limited_body(999))]),
        retries=3,
        sleep_threshold=60,
    )

    with pytest.raises(TooManyRequests):
        await client(UserGetBalance())

    assert isinstance(client.session, FakeSession)
    assert client.session.calls == 1


async def test_non_numeric_retry_after_raises_too_many_requests(
    session_factory: SessionFactory,
) -> None:
    """Regression: a text wait was compared with the number threshold
    and raised TypeError instead of TooManyRequests."""

    client = Client(
        api_key="K",
        session_factory=session_factory([(429, rate_limited_body("soon"))]),
        retries=3,
        sleep_threshold=60,
    )

    with pytest.raises(TooManyRequests):
        await client(UserGetBalance())


async def test_still_rate_limited_after_last_attempt_raises_too_many_requests(
    session_factory: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def no_sleep(s: float) -> None:
        return None

    monkeypatch.setattr("asyncio.sleep", no_sleep)
    client = Client(
        api_key="K",
        session_factory=session_factory([(429, rate_limited_body(1))]),
        retries=2,
        sleep_threshold=60,
    )

    with pytest.raises(TooManyRequests):
        await client(UserGetBalance())

    assert isinstance(client.session, FakeSession)
    assert client.session.calls == 2


# --- timeouts ------------------------------------------------------------


async def test_timeout_is_not_retried(session_factory: SessionFactory) -> None:
    """Regression: a timed-out request was sent again, which could repeat a
    purchase the server had already made."""

    client = Client(api_key="K", session_factory=TimingOutSession, retries=3)

    with pytest.raises(TimeoutError, match="UserGetBalance"):
        await client(UserGetBalance())

    assert isinstance(client.session, TimingOutSession)
    assert client.session.calls == 1


# --- server and connection errors ----------------------------------------


@pytest.fixture
def slept(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Replace `asyncio.sleep`, and return the waits it was asked for."""
    waits: list[float] = []

    async def fake_sleep(s: float) -> None:
        waits.append(s)

    monkeypatch.setattr("asyncio.sleep", fake_sleep)
    return waits


@pytest.mark.parametrize(
    "status,error_id", [(500, "INTERNAL_SERVER_ERROR"), (503, "API_UNAVAILABLE")]
)
async def test_known_server_error_is_retried_after_retry_delay(
    session_factory: SessionFactory, slept: list[float], status: int, error_id: str
) -> None:
    responses = [(status, error_body(error_id)), (status, error_body(error_id)), (200, OK_BODY)]
    client = Client(
        api_key="K", session_factory=session_factory(responses), retries=3, retry_delay=7
    )

    assert (await client(UserGetBalance())).total == 1.0
    assert slept == [7, 7]


async def test_attempts_are_shared_by_every_kind_of_error(
    session_factory: SessionFactory, slept: list[float]
) -> None:
    responses = [(429, rate_limited_body(2)), (500, error_body("INTERNAL_SERVER_ERROR"))]
    client = Client(
        api_key="K", session_factory=session_factory(responses), retries=3, retry_delay=7
    )

    with pytest.raises(ApiError):
        await client(UserGetBalance())

    assert slept == [2, 7]


@pytest.mark.parametrize(
    "status,body",
    [
        (502, "<html>bad gateway</html>"),
        (500, "<html>proxy error</html>"),
        (500, '{"ok": false, "error": {"id": null, "message": "general"}}'),
        (500, error_body("SOMETHING_NEW")),
        (504, error_body("GATEWAY_TIMEOUT")),
        (409, error_body("TG_ACCOUNT_FLOOD_WAIT", {"wait_seconds": 1})),
        (200, "not json"),
    ],
)
async def test_other_errors_are_not_retried(
    session_factory: SessionFactory, slept: list[float], status: int, body: str
) -> None:
    """The server may have run the request already, so sending it again could repeat a purchase."""
    client = Client(api_key="K", session_factory=session_factory([(status, body)]), retries=3)

    with pytest.raises(ApiError):
        await client(UserGetBalance())

    assert slept == []


async def test_connection_that_never_opened_is_retried(slept: list[float]) -> None:
    class Offline(FakeSession):
        async def make_request(
            self, request_data: RequestData, *, timeout: Number | None
        ) -> tuple[int, str]:
            self.calls += 1
            raise ConnectionFailedError

    client = Client(api_key="K", session_factory=Offline, retries=2)

    with pytest.raises(ConnectionFailedError):
        await client(UserGetBalance())

    assert slept == [5]


async def test_server_errors_are_not_retried_by_default(
    session_factory: SessionFactory, slept: list[float]
) -> None:
    responses = [(500, error_body("INTERNAL_SERVER_ERROR")), (200, OK_BODY)]
    client = Client(api_key="K", session_factory=session_factory(responses))

    with pytest.raises(ApiError):
        await client(UserGetBalance())

    assert slept == []


async def test_per_call_options_override_the_client(
    session_factory: SessionFactory, slept: list[float]
) -> None:
    responses = [(500, error_body("INTERNAL_SERVER_ERROR")), (200, OK_BODY)]
    client = Client(
        api_key="K", session_factory=session_factory(responses), retries=1, retry_delay=7
    )

    await client(UserGetBalance(), retries=2, retry_delay=0.5)

    assert slept == [0.5]

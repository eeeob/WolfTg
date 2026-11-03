"""AiohttpSession: options passed to aiohttp, timeout translation, and lifecycle.

These exercise the real transport class (not the fake sessions used elsewhere),
because the retry loop keys on the builtin TimeoutError and aiohttp raises its own.
"""

from __future__ import annotations as _annotations

import asyncio
import sys
from typing import Any, NoReturn, cast

import aiohttp
import pytest

from WolfTg import Client
from WolfTg.methods import GetBalance
from WolfTg.models import RequestData
from WolfTg.session import AiohttpSession

if sys.version_info >= (3, 11):
    from typing import Self
else:
    from typing_extensions import Self

REQUEST = RequestData(method="GET", headers={"X-API-Key": "K"}, url="https://example.invalid/x")
BODY = '{"ok": true, "result": {"balances": {}, "total": 0}}'


class _AsyncRespCtx:
    """Minimal async context manager mimicking aiohttp's request()."""

    def __init__(self, status: int, body: str) -> None:
        self._status = status
        self._body = body

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc_info: object) -> bool:
        return False

    @property
    def status(self) -> int:
        return self._status

    async def text(self) -> str:
        return self._body


class _RaisingClientSession:
    """Stands in for aiohttp.ClientSession and always raises `exc`."""

    closed = False

    def __init__(self, exc: Exception) -> None:
        self._exc = exc
        self.calls = 0

    def request(self, *args: Any, **kwargs: Any) -> NoReturn:
        self.calls += 1
        raise self._exc


# --- options -------------------------------------------------------------


def test_aiohttp_connector_options_are_stored() -> None:
    session = AiohttpSession(None, limit=7, limit_per_host=3, ttl_dns_cache=99)

    assert session._connector_init == {
        "limit": 7,
        "limit_per_host": 3,
        "ttl_dns_cache": 99,
        "loop": None,
    }


async def test_aiohttp_start_creates_and_stop_closes_the_session() -> None:
    session = AiohttpSession(None)
    assert session._session is None

    await session.start()
    assert isinstance(session._session, aiohttp.ClientSession)
    assert not session._session.closed

    await session.stop()
    assert session._session.closed


async def test_aiohttp_client_end_to_end_success() -> None:
    class Recording:
        closed = False

        def request(self, method: str, url: str, **kwargs: Any) -> _AsyncRespCtx:
            return _AsyncRespCtx(200, BODY)

    class Fixed(AiohttpSession):
        async def start(self) -> None:
            self._session = cast("aiohttp.ClientSession", Recording())

    client = Client(api_key="K", session_factory=Fixed)
    await client.start()

    assert (await client(GetBalance())).total == 0


@pytest.mark.parametrize(
    ("session_timeout", "timeout", "expected_total"),
    [(None, 12, 12.0), (None, None, 60.0), (5, None, 5.0)],
)
async def test_aiohttp_timeout_reaches_aiohttp_as_client_timeout(
    session_timeout: int | None, timeout: int | None, expected_total: float
) -> None:
    """Regression: no per-call timeout must fall back to the session's current
    `timeout` -- aiohttp reads timeout=None as "no limit at all", and a value
    set on the session after it was built used to be ignored."""

    seen: dict[str, Any] = {}

    class Recording:
        closed = False

        def request(self, method: str, url: str, **kwargs: Any) -> NoReturn:
            seen.update(kwargs)
            msg = "stop here"
            raise aiohttp.ServerTimeoutError(msg)

    session = AiohttpSession(None)
    session._session = cast("aiohttp.ClientSession", Recording())
    if session_timeout is not None:
        session.timeout = session_timeout

    try:
        await session.make_request(REQUEST, timeout=timeout)
    except TimeoutError:
        pass

    assert isinstance(seen["timeout"], aiohttp.ClientTimeout)
    assert seen["timeout"].total == expected_total


def test_client_forwards_transport_kwargs_end_to_end() -> None:
    client = Client(
        api_key="K",
        session_kwargs={"timeout": 11, "limit": 4},
    )

    assert isinstance(client.session, AiohttpSession)
    assert client.session.timeout == 11
    assert client.session._connector_init["limit"] == 4


# --- timeouts ------------------------------------------------------------


_AIOHTTP_TIMEOUTS: list[Exception] = [aiohttp.ServerTimeoutError("t"), asyncio.TimeoutError("t")]
# ConnectionTimeoutError only exists in aiohttp >= 3.10 (the floor is 3.9).
if hasattr(aiohttp, "ConnectionTimeoutError"):
    _AIOHTTP_TIMEOUTS.append(aiohttp.ConnectionTimeoutError("t"))


@pytest.mark.parametrize("exc", _AIOHTTP_TIMEOUTS)
async def test_aiohttp_timeouts_are_translated_to_builtin_timeout_error(exc: Exception) -> None:
    """On Python < 3.11 asyncio.TimeoutError is not the builtin TimeoutError,
    so aiohttp's timeouts must be translated to reach the session as one."""

    http = _RaisingClientSession(exc)

    class Fixed(AiohttpSession):
        async def start(self) -> None:
            self._session = cast("aiohttp.ClientSession", http)

    client = Client(api_key="K", session_factory=lambda c, **kw: Fixed(c, retries=3, **kw))
    await client.start()

    with pytest.raises(TimeoutError):
        await client(GetBalance())

    assert http.calls == 1


async def test_aiohttp_non_timeout_errors_still_propagate() -> None:
    http = _RaisingClientSession(aiohttp.ClientConnectionError("refused"))

    class Fixed(AiohttpSession):
        async def start(self) -> None:
            self._session = cast("aiohttp.ClientSession", http)

    client = Client(api_key="K", session_factory=lambda c, **kw: Fixed(c, retries=3, **kw))
    await client.start()

    with pytest.raises(aiohttp.ClientConnectionError):
        await client(GetBalance())

    assert http.calls == 1


# --- lifecycle -----------------------------------------------------------


async def test_aiohttp_transport_requires_start() -> None:
    client = Client(api_key="K")

    with pytest.raises(RuntimeError, match="not started"):
        await client(GetBalance())


async def test_aiohttp_transport_start_is_idempotent() -> None:
    session = AiohttpSession(None)

    await session.start()
    first = session._session
    await session.start()

    assert session._session is first

    await session.stop()

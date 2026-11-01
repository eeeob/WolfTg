"""Transport-level regression tests.

These exercise the real transport classes (not the fake sessions used
elsewhere), because the retry loop keys on the builtin TimeoutError and
each transport raises its own timeout type.
"""

from __future__ import annotations as _annotations

import asyncio
from typing import Any, NoReturn, cast

import aiohttp
import pytest
import requests

from WolfTg import AsyncClient, Client
from WolfTg.methods import GetBalance
from WolfTg.synchronous.session.requests import RequestsSession
from WolfTg.asynchronous.session.aiohttp import AiohttpSession


class _RaisingHttpSession:
    """Stands in for requests.Session and always raises `exc`."""

    def __init__(self, exc: Exception) -> None:
        self._exc = exc
        self.calls = 0

    def request(self, *args: Any, **kwargs: Any) -> NoReturn:
        self.calls += 1
        raise self._exc


@pytest.mark.parametrize(
    "exc",
    [
        requests.exceptions.Timeout("t"),
        requests.exceptions.ConnectTimeout("t"),
        requests.exceptions.ReadTimeout("t"),
    ],
)
def test_requests_timeouts_are_translated_to_builtin_timeout_error(exc: Exception) -> None:
    """requests' Timeout is an OSError, not a builtin TimeoutError.

    Without translation the retry loop's `except TimeoutError` misses it and
    the error escapes on the first attempt.
    """

    http = _RaisingHttpSession(exc)

    class Fixed(RequestsSession):
        def start(self) -> None:
            self._session = cast("requests.Session", http)

    client = Client(api_key="K", session_factory=lambda c, **kw: Fixed(c, retries=3, **kw))
    client.start()

    with pytest.raises(TimeoutError):
        client(GetBalance())

    # all three attempts must have been made, not just one
    assert http.calls == 3


def test_requests_non_timeout_errors_still_propagate() -> None:
    """Only timeouts are translated; other transport errors must not be retried."""

    http = _RaisingHttpSession(requests.exceptions.SSLError("bad cert"))

    class Fixed(RequestsSession):
        def start(self) -> None:
            self._session = cast("requests.Session", http)

    client = Client(api_key="K", session_factory=lambda c, **kw: Fixed(c, retries=3, **kw))
    client.start()

    with pytest.raises(requests.exceptions.SSLError):
        client(GetBalance())

    assert http.calls == 1


class _RaisingClientSession:
    """Stands in for aiohttp.ClientSession and always raises `exc`."""

    closed = False

    def __init__(self, exc: Exception) -> None:
        self._exc = exc
        self.calls = 0

    def request(self, *args: Any, **kwargs: Any) -> NoReturn:
        self.calls += 1
        raise self._exc


_AIOHTTP_TIMEOUTS: list[Exception] = [aiohttp.ServerTimeoutError("t"), asyncio.TimeoutError("t")]
# ConnectionTimeoutError only exists in aiohttp >= 3.10 (the floor is 3.9).
if hasattr(aiohttp, "ConnectionTimeoutError"):
    _AIOHTTP_TIMEOUTS.append(aiohttp.ConnectionTimeoutError("t"))


@pytest.mark.parametrize("exc", _AIOHTTP_TIMEOUTS)
async def test_aiohttp_timeouts_are_translated_to_builtin_timeout_error(exc: Exception) -> None:
    """On Python < 3.11 asyncio.TimeoutError is not the builtin TimeoutError,
    so aiohttp's timeouts must be translated or async retries never fire."""

    http = _RaisingClientSession(exc)

    class Fixed(AiohttpSession):
        async def start(self) -> None:
            self._session = cast("aiohttp.ClientSession", http)

    client = AsyncClient(api_key="K", session_factory=lambda c, **kw: Fixed(c, retries=3, **kw))
    await client.start()

    with pytest.raises(TimeoutError):
        await client(GetBalance())

    assert http.calls == 3


async def test_aiohttp_non_timeout_errors_still_propagate() -> None:
    http = _RaisingClientSession(aiohttp.ClientConnectionError("refused"))

    class Fixed(AiohttpSession):
        async def start(self) -> None:
            self._session = cast("aiohttp.ClientSession", http)

    client = AsyncClient(api_key="K", session_factory=lambda c, **kw: Fixed(c, retries=3, **kw))
    await client.start()

    with pytest.raises(aiohttp.ClientConnectionError):
        await client(GetBalance())

    assert http.calls == 1

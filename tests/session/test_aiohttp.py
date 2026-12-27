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
from WolfTg.errors import ConnectionFailedError
from WolfTg.methods import UserGetBalance
from WolfTg.session import AiohttpSession

if sys.version_info >= (3, 11):
    from typing import Self
else:
    from typing_extensions import Self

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
    session = AiohttpSession(limit=7, limit_per_host=3, ttl_dns_cache=99)

    assert session._connector_init == {
        "limit": 7,
        "limit_per_host": 3,
        "ttl_dns_cache": 99,
        "loop": None,
    }


async def test_aiohttp_start_creates_and_stop_closes_the_session() -> None:
    session = AiohttpSession()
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

    assert (await client(UserGetBalance())).total == 0


@pytest.mark.parametrize(
    ("client_timeout", "call_options", "expected_total"),
    [
        (60, {}, 60),
        (5, {}, 5),
        (5, {"timeout": 12}, 12),
        (5, {"timeout": None}, None),
        (None, {}, None),
        (None, {"timeout": 12}, 12),
    ],
)
async def test_aiohttp_timeout_reaches_aiohttp_as_client_timeout(
    client_timeout: int | None, call_options: dict[str, Any], expected_total: int | None
) -> None:
    """Regression: no per-call timeout must fall back to the client's current
    `timeout`, even one set after the client was built; only an explicit None
    means "no limit"."""

    seen: dict[str, Any] = {}

    class Recording:
        closed = False

        def request(self, method: str, url: str, **kwargs: Any) -> _AsyncRespCtx:
            seen.update(kwargs)
            return _AsyncRespCtx(200, BODY)

    class Fixed(AiohttpSession):
        async def start(self) -> None:
            self._session = cast("aiohttp.ClientSession", Recording())

    client = Client(api_key="K", session_factory=Fixed)
    await client.start()
    client.timeout = client_timeout

    await client(UserGetBalance(), **call_options)

    assert isinstance(seen["timeout"], aiohttp.ClientTimeout)
    assert seen["timeout"].total == expected_total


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

    client = Client(api_key="K", session_factory=Fixed)
    await client.start()

    with pytest.raises(TimeoutError):
        await client(UserGetBalance())


async def test_aiohttp_non_timeout_errors_still_propagate() -> None:
    http = _RaisingClientSession(aiohttp.ClientConnectionError("refused"))

    class Fixed(AiohttpSession):
        async def start(self) -> None:
            self._session = cast("aiohttp.ClientSession", http)

    client = Client(api_key="K", session_factory=Fixed, retries=3)
    await client.start()

    with pytest.raises(aiohttp.ClientConnectionError):
        await client(UserGetBalance())

    assert http.calls == 1


# --- connections ---------------------------------------------------------


def _url(server: asyncio.Server) -> str:
    port = server.sockets[0].getsockname()[1]
    return f"http://127.0.0.1:{port}"


async def test_refused_connection_is_a_connection_failed_error() -> None:
    server = await asyncio.start_server(lambda r, w: None, "127.0.0.1", 0)
    url = _url(server)
    server.close()
    await server.wait_closed()

    async with Client(api_key="K", base_url=url) as client:
        with pytest.raises(ConnectionFailedError):
            await client(UserGetBalance())


@pytest.mark.parametrize("dropped", [1, 2], ids=["new connection", "kept-alive connection"])
async def test_request_whose_connection_drops_is_not_sent_again(dropped: int) -> None:
    """Regression: aiohttp itself resends a GET whose connection drops, and
    buying is a GET here, so a purchase could run twice."""
    requests = 0

    async def serve(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        nonlocal requests
        while True:
            try:
                head = await reader.readuntil(b"\r\n\r\n")
            except asyncio.IncompleteReadError:
                break
            length = int(head.lower().split(b"content-length: ")[1].split(b"\r\n")[0])
            await reader.readexactly(length)
            requests += 1
            if requests == dropped:  # received, maybe already run, but never answered
                break
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n" % len(BODY))
            writer.write(BODY.encode())
            await writer.drain()
        writer.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)

    async with server, Client(api_key="K", base_url=_url(server), retries=3) as client:
        for _ in range(dropped - 1):
            await client(UserGetBalance())
        with pytest.raises(aiohttp.ClientConnectionError):
            await client(UserGetBalance())

    assert requests == dropped


# --- lifecycle -----------------------------------------------------------


async def test_aiohttp_transport_requires_start() -> None:
    client = Client(api_key="K")

    with pytest.raises(RuntimeError, match="not started"):
        await client(UserGetBalance())


async def test_aiohttp_transport_start_is_idempotent() -> None:
    session = AiohttpSession()

    await session.start()
    first = session._session
    await session.start()

    assert session._session is first

    await session.stop()

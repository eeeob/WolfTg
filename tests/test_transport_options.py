"""Options the real transports pass through to the underlying HTTP client."""

from __future__ import annotations as _annotations

import sys
from typing import TYPE_CHECKING, Any, NoReturn, cast

import aiohttp
from requests.adapters import HTTPAdapter

from WolfTg import Client, AsyncClient
from WolfTg.methods import GetBalance
from WolfTg.models import RequestData
from WolfTg.synchronous.session.requests import RequestsSession
from WolfTg.asynchronous.session.aiohttp import AiohttpSession

if sys.version_info >= (3, 11):
    from typing import Self
else:
    from typing_extensions import Self

if TYPE_CHECKING:
    import requests

REQUEST = RequestData(method="GET", headers={"X-API-Key": "K"}, url="https://example.invalid/x")
BODY = '{"ok": true, "result": {"balances": {}, "total": 0}}'


class _RecordingHttpSession:
    closed = False

    def __init__(self) -> None:
        self.seen: list[dict[str, Any]] = []

    def request(self, method: str, url: str, **kwargs: Any) -> _Resp:
        self.seen.append(kwargs)
        return _Resp()


class _Resp:
    status_code = 200
    text = BODY


def test_requests_uses_session_timeout_by_default() -> None:
    session = RequestsSession(None, timeout=42)
    http = _RecordingHttpSession()
    # duck-typed stand-in for requests.Session
    session._session = cast("requests.Session", http)

    session.make_request(REQUEST)

    assert http.seen[0]["timeout"] == 42


def test_requests_per_call_timeout_overrides_session_default() -> None:
    session = RequestsSession(None, timeout=42)
    http = _RecordingHttpSession()
    session._session = cast("requests.Session", http)

    session.make_request(REQUEST, timeout=5)

    assert http.seen[0]["timeout"] == 5


def test_requests_pool_options_reach_the_adapter() -> None:
    session = RequestsSession(None, pool_connections=3, pool_maxsize=9)

    assert session._adapter_init == {"pool_connections": 3, "pool_maxsize": 9}

    session.start()
    try:
        assert session._session is not None
        adapter = session._session.get_adapter("https://example.invalid")
        assert isinstance(adapter, HTTPAdapter)
        assert adapter._pool_connections == 3
        assert adapter._pool_maxsize == 9
    finally:
        session.stop()


def test_requests_start_creates_and_stop_closes_the_session() -> None:
    session = RequestsSession(None)
    assert session._session is None

    session.start()
    assert session._session is not None

    session.stop()
    assert session._session is None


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


async def test_aiohttp_returns_status_and_body_on_success() -> None:
    """Covers the happy path through the real AiohttpSession.make_request."""

    class Recording:
        closed = False

        def request(self, method: str, url: str, **kwargs: Any) -> _AsyncRespCtx:
            return _AsyncRespCtx(200, BODY)

    session = AiohttpSession(None)
    # duck-typed stand-in for aiohttp.ClientSession
    session._session = cast("aiohttp.ClientSession", Recording())

    status, body = await session.make_request(REQUEST)

    assert status == 200
    assert body == BODY


async def test_aiohttp_client_end_to_end_success() -> None:
    class Recording:
        closed = False

        def request(self, method: str, url: str, **kwargs: Any) -> _AsyncRespCtx:
            return _AsyncRespCtx(200, BODY)

    class Fixed(AiohttpSession):
        async def start(self) -> None:
            self._session = cast("aiohttp.ClientSession", Recording())

    client = AsyncClient(api_key="K", session_factory=Fixed)
    await client.start()

    assert (await client(GetBalance())).total == 0


async def test_aiohttp_per_call_timeout_is_converted() -> None:
    """A per-call timeout must be wrapped in ClientTimeout, not passed raw."""

    seen: dict[str, Any] = {}

    class Recording:
        closed = False

        def request(self, method: str, url: str, **kwargs: Any) -> NoReturn:
            seen.update(kwargs)
            msg = "stop here"
            raise aiohttp.ServerTimeoutError(msg)

    session = AiohttpSession(None)
    session._session = cast("aiohttp.ClientSession", Recording())

    try:
        await session.make_request(REQUEST, timeout=12)
    except TimeoutError:
        pass

    assert isinstance(seen["timeout"], aiohttp.ClientTimeout)
    assert seen["timeout"].total == 12.0


def test_client_forwards_transport_kwargs_end_to_end() -> None:
    client = Client(
        api_key="K",
        session_kwargs={"timeout": 11, "pool_maxsize": 4},
    )

    assert isinstance(client.session, RequestsSession)
    assert client.session.timeout == 11
    assert client.session._adapter_init["pool_maxsize"] == 4


def test_async_client_forwards_transport_kwargs_end_to_end() -> None:
    client = AsyncClient(
        api_key="K",
        session_kwargs={"timeout": 11, "limit": 4},
    )

    assert isinstance(client.session, AiohttpSession)
    assert client.session.timeout == 11
    assert client.session._connector_init["limit"] == 4
